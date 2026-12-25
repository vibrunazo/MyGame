#include "KnockdownComponent.h"
#include "MyCharacter.h"
#include "AssAbilitySystemComponent.h"
#include "AssAbilityTemplate.h"
#include "AssAttributeSet.h"
#include "AssCombatComponent.h"
#include "AssTags.h"
#include "AssTestProbe.h"
#include "Abilities/GameplayAbilityTypes.h"
#include "Animation/AnimMontage.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/WidgetComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "GameplayEffectTypes.h"
#include "TimerManager.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	// A hit's launch starts 0.05 s after it (UAssCombatComponent::ApplyLaunchBack); a body still on the floor well after
	// that wasn't thrown, and lies down where it stands
	constexpr float LaunchWait = 0.2f;
	// More than any stun's power: no stun lands on a body that was knocked down. Not Ass.Status.StunImmune, which makes
	// every hit on it look blocked
	constexpr float KnockedStunArmor = 1.0e6f;
	// Seconds into the fall before the limbs hang loose: by then the turn to fall on its back, made in one frame, is over,
	// or the arms would be whipped around by it
	constexpr float LooseDelay = 0.05f;
}

UKnockdownComponent::UKnockdownComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

AMyCharacter* UKnockdownComponent::GetChar() const
{
	return GetOwner<AMyCharacter>();
}

void UKnockdownComponent::Begin(UAssAbilitySystemComponent* InAbilitySystem)
{
	AbilitySystem = InAbilitySystem;
	if (!AbilitySystem) return;
	AbilitySystem->GenericGameplayEventCallbacks.FindOrAdd(AssTags::Event_Staggered).AddUObject(this, &UKnockdownComponent::OnStaggered);
	AbilitySystem->GetGameplayAttributeValueChangeDelegate(UAssAttributeSet::GetPoiseAttribute()).AddUObject(this, &UKnockdownComponent::OnPoiseChanged);
	for (const TSoftObjectPtr<UAssAbilityTemplate>& Template : { RisingAttack, RisingRoll })
	{
		if (Template.IsNull()) continue;
		// no slot: only this component starts them
		FAssAbilityGrant Grant;
		Grant.Template = Template;
		Grant.SlotKey = -1;
		GetChar()->GiveGrant(Grant);
	}
}

void UKnockdownComponent::OnPoiseChanged(const FOnAttributeChangeData& Change)
{
	FTimerManager& Timers = GetWorld()->GetTimerManager();
	// at 0 it is knocked down, and the stagger's end brings Poise back
	if (Change.NewValue <= 0.f || Change.NewValue >= AbilitySystem->GetNumericAttribute(UAssAttributeSet::GetMaxPoiseAttribute())) Timers.ClearTimer(RecoverTimer);
	else if (Change.NewValue < Change.OldValue) Timers.SetTimer(RecoverTimer, this, &UKnockdownComponent::Recover, RecoverTime);
}

void UKnockdownComponent::Recover()
{
	AbilitySystem->SetNumericAttributeBase(UAssAttributeSet::GetPoiseAttribute(), AbilitySystem->GetNumericAttribute(UAssAttributeSet::GetMaxPoiseAttribute()));
}

void UKnockdownComponent::OnStaggered(const FGameplayEventData* Event)
{
	AMyCharacter* Char = GetChar();
	if (!Char || !Char->IsAlive() || IsKnockedDown()) return;
	// a move no stun stops isn't stopped by a knockdown either: the next frame only fills Poise again (the plugin binds
	// that to the stagger's end after this event)
	bRefused = AbilitySystem->HasMatchingGameplayTag(AssTags::Status_StunImmune);
	if (bRefused) return;

	State = EKnockdownState::Falling;
	StateTime = KnockedTime = 0.f;
	bThrown = false;
	Wanted.Reset();
	Give(AssTags::Status_NoControl);
	AbilitySystem->ApplyModToAttribute(UAssAttributeSet::GetStunArmorAttribute(), EGameplayModOp::Additive, KnockedStunArmor);
	AbilitySystem->CancelAbilities();
	Char->SetRunning(false);

	// it's thrown the way the attacker faces, or backwards with none; a rising attack hits all around it, so away from it
	const AActor* Attacker = Event ? Event->Instigator.Get() : nullptr;
	FVector Away = Attacker ? Attacker->GetActorForwardVector() : -Char->GetActorForwardVector();
	if (const AMyCharacter* Rising = Cast<AMyCharacter>(Attacker); Rising && Rising->Knockdown->IsKnockedDown())
	{
		Away = (Char->GetActorLocation() - Rising->GetActorLocation()).GetSafeNormal2D(UE_SMALL_NUMBER, Away);
	}
	// the launch goes along the forward of the actor it's given; then it turns, to fall on its back. This hit's own launch,
	// if it has one, takes this one's place
	Face(Away);
	UAssCombatComponent::Find(Char)->ApplyLaunchBack(Char, ThrowBack);
	Face(-Away);
	Play(FallMontage);
}

void UKnockdownComponent::Advance(float DeltaTime)
{
	if (State == EKnockdownState::None && !bRefused) return;
	const AMyCharacter* Char = GetChar();
	StateTime += DeltaTime;
	KnockedTime += DeltaTime;
	// back to the animation in time for a move to get up with (GetUp says why)
	const bool bRises = Wanted.IsSet() && Wanted.GetValue() != EGetUp::Plain && StateTime >= MinDownTime - LooseBlendTime;
	const bool bLoose = State == EKnockdownState::Falling ? StateTime >= LooseDelay : State == EKnockdownState::Down && !bRises;
	SetLoose(FMath::FInterpConstantTo(Loose, bLoose ? 1.f : 0.f, DeltaTime, 1.f / LooseBlendTime));
	switch (State)
	{
	case EKnockdownState::None:
		Stop();
		break;
	case EKnockdownState::Falling:
	{
		if (StateTime >= AirHitTime) SetOutOfReach();
		const bool bFalling = Char->GetCharacterMovement()->IsFalling();
		bThrown |= bFalling;
		if (bThrown ? !bFalling : StateTime > LaunchWait) Land();
		break;
	}
	case EKnockdownState::Down:
		if (StateTime >= (Wanted.IsSet() ? MinDownTime : MaxDownTime)) GetUp();
		break;
	case EKnockdownState::GettingUp:
	{
		// halfway up its body is no longer on the floor
		if (StateTime >= StandUpTime * 0.5f) SetLying(false);
		const FGameplayAbilitySpec* Move = RisingMove.IsValid() ? AbilitySystem->FindAbilitySpecFromHandle(RisingMove) : nullptr;
		if (Move ? !Move->IsActive() : StateTime >= StandUpTime) Stop();
		break;
	}
	}
}

void UKnockdownComponent::Land()
{
	State = EKnockdownState::Down;
	StateTime = 0.f;
	if (Wanted.IsSet() && KnockedTime - WantedAt > PressMemory) Wanted.Reset();
	SetOutOfReach();
	SetLying(true);
	// others walk over it
	Give(AssTags::Status_NoPawnBlock);
	Play(LandMontage);
	if (LandSound)
	{
		ASS_TEST_PROBE(GetOwner(), "sound", nullptr, LandSound->GetPathName());
		UGameplayStatics::PlaySoundAtLocation(this, LandSound, GetOwner()->GetActorLocation());
	}
}

bool UKnockdownComponent::RequestGetUp(EGetUp How, FVector2D Direction)
{
	if (State == EKnockdownState::Falling || State == EKnockdownState::Down)
	{
		Wanted = How;
		WantedAt = KnockedTime;
		WantedDirection = Direction;
	}
	return IsKnockedDown();
}

void UKnockdownComponent::GetUp()
{
	AMyCharacter* Char = GetChar();
	const EGetUp How = Wanted.Get(EGetUp::Plain);
	State = EKnockdownState::GettingUp;
	StateTime = 0.f;
	RisingMove = FGameplayAbilitySpecHandle();
	if (How != EGetUp::Plain)
	{
		SetLying(false);
		const FVector2D Held = Char->GetHeldDirection();
		FVector Direction(Held.IsNearlyZero() ? WantedDirection : Held, 0.f);
		if (Direction.IsNearlyZero() && How == EGetUp::Roll) Direction = -Char->GetActorForwardVector();
		// a move starts with no loose limb: with one, the engine finishes the whole body's pose after the physics, and the
		// move's hits, which are sampled then, would come later in the frame than any other move's
		SetLoose(0.f);
		// the roll goes backwards, over the shoulders
		if (!Direction.IsNearlyZero()) Face(How == EGetUp::Roll ? -Direction : Direction);
		const FGameplayAbilitySpecHandle Move = Char->FindGrant(How == EGetUp::Attack ? RisingAttack : RisingRoll);
		if (Move.IsValid() && AbilitySystem->TryActivateGrant(Move)) RisingMove = Move;
	}
	if (!RisingMove.IsValid()) StandUpTime = Play(GetUpMontage);
}

void UKnockdownComponent::Stop()
{
	const bool bWasDown = IsKnockedDown();
	State = EKnockdownState::None;
	bRefused = false;
	SetLoose(0.f);
	SetLying(false);
	if (!AbilitySystem) return;
	if (bWasDown) AbilitySystem->ApplyModToAttribute(UAssAttributeSet::GetStunArmorAttribute(), EGameplayModOp::Additive, -KnockedStunArmor);
	AbilitySystem->RemoveLooseGameplayTags(Given);
	Given.Reset();
	EndStagger();
}

void UKnockdownComponent::SetLying(bool bLying)
{
	if (bLying == (StandingHalfHeight > 0.f)) return;
	AMyCharacter* Char = GetChar();
	UCapsuleComponent* Capsule = Char->GetCapsuleComponent();
	const float Old = Capsule->GetUnscaledCapsuleHalfHeight();
	const float New = bLying ? FMath::Max(LyingHalfHeight, Capsule->GetUnscaledCapsuleRadius()) : StandingHalfHeight;
	StandingHalfHeight = bLying ? Old : 0.f;
	const FVector Lower(0.f, 0.f, Old - New);
	auto Move = [&] { Char->SetActorLocation(Char->GetActorLocation() - Lower * Capsule->GetShapeScale(), false, nullptr, ETeleportType::TeleportPhysics); };
	// the bottom of the capsule stays on the floor, and it never reaches into it on the way
	if (!bLying) Move();
	Capsule->SetCapsuleHalfHeight(New);
	if (bLying) Move();
	Char->GetMesh()->AddRelativeLocation(Lower, false, nullptr, ETeleportType::TeleportPhysics);
	if (Char->HealthBarComp) Char->HealthBarComp->AddRelativeLocation(Lower);
	Char->GetCharacterMovement()->bForceNextFloorCheck = true;
}

void UKnockdownComponent::SetLoose(float Amount)
{
	Amount = LooseWeight > 0.f ? Amount : 0.f;
	if (Amount == Loose) return;
	USkeletalMeshComponent* Mesh = GetChar()->GetMesh();
	const bool bStarts = Loose == 0.f, bEnds = Amount == 0.f;
	Loose = Amount;
	if (bStarts)
	{
		MeshCollision = Mesh->GetCollisionEnabled();
		Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	}
	for (const FName& Bone : LooseBones)
	{
		if (bStarts || bEnds) Mesh->SetAllBodiesBelowSimulatePhysics(Bone, bStarts, true);
		Mesh->SetAllBodiesBelowPhysicsBlendWeight(Bone, Amount * LooseWeight, false, true);
	}
	if (bEnds) Mesh->SetCollisionEnabled(MeshCollision);
}

void UKnockdownComponent::EndStagger()
{
	AbilitySystem->RemoveActiveEffectsWithGrantedTags(FGameplayTagContainer(AssTags::Status_Staggered));
}

void UKnockdownComponent::SetOutOfReach()
{
	Give(AssTags::Layer_Down);
	Give(AssTags::Status_Unpushable);
}

void UKnockdownComponent::Give(const FGameplayTag& Tag)
{
	if (Given.HasTagExact(Tag)) return;
	Given.AddTag(Tag);
	AbilitySystem->AddLooseGameplayTag(Tag);
}

void UKnockdownComponent::Face(const FVector& Direction) const
{
	const FRotator Yaw(0.f, Direction.Rotation().Yaw, 0.f);
	GetChar()->SetActorRotation(Yaw);
	if (AController* Controller = GetChar()->GetController()) Controller->SetControlRotation(Yaw);
}

float UKnockdownComponent::Play(UAnimMontage* Montage) const
{
	if (!Montage) return 0.f;
	// the one it blends out of may sit in another slot
	GetChar()->StopAnimMontage();
	return GetChar()->PlayAnimMontage(Montage) - Montage->GetDefaultBlendOutTime();
}
