#include "AutoTargetComponent.h"
#include "AssAbilityDefinition.h"
#include "AssCombatLibrary.h"
#include "AssTags.h"
#include "MyCharacter.h"
#include "MyPlayerController.h"
#include "../Level/FloorBuilder.h"
#include "../Level/RunSubsystem.h"

#include "AbilitySystemComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"

UAutoTargetComponent::UAutoTargetComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
}

void UAutoTargetComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (IsValid(Ring)) Ring->Destroy();
	Super::EndPlay(Reason);
}

AMyCharacter* UAutoTargetComponent::GetPlayer() const
{
	const APlayerController* Controller = GetOwner<APlayerController>();
	AMyCharacter* Player = Controller ? Controller->GetPawn<AMyCharacter>() : nullptr;
	return Player && Player->IsAlive() ? Player : nullptr;
}

void UAutoTargetComponent::SetAutoTarget(bool bOn)
{
	bAutoTarget = bOn;
	Target = nullptr;
	TimeToRetarget = 0.f;
}

void UAutoTargetComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	const AMyCharacter* Player = GetPlayer();
	if (!Player || !bAutoTarget || !CanTarget(*Player, Target.Get())) Target = nullptr;
	// in the middle of a move it stays the one the move went at
	if (Player && bAutoTarget && !Player->GetAbilitySystemComponent()->HasMatchingGameplayTag(AssTags::State_Attacking))
	{
		TimeToRetarget -= DeltaTime;
		if (AMyCharacter* Held = Pick(*Player, true, nullptr))
		{
			Target = Held;
			TimeToRetarget = RetargetTime;
		}
		else if (!Target.IsValid() || TimeToRetarget <= 0.f)
		{
			Target = Pick(*Player, false, nullptr);
			TimeToRetarget = RetargetTime;
		}
	}
	ShowRing();
}

bool UAutoTargetComponent::CanTarget(const AMyCharacter& Player, AMyCharacter* Enemy) const
{
	if (!Enemy || Enemy == &Player || Enemy->IsHidden() || Enemy->Team == Player.Team || !Enemy->IsAlive()) return false;
	if (FVector::Dist2D(Player.GetActorLocation(), Enemy->GetActorLocation()) > Range) return false;
	// not through a wall
	AFloorBuilder* Builder = URunSubsystem::GetFloorBuilder(this);
	if (!Builder) return true;
	const FTileCoord Mine = Builder->GetTileFromLoc(Player.GetActorLocation()), Its = Builder->GetTileFromLoc(Enemy->GetActorLocation());
	return Builder->GetRoomOfTile(FIntPoint(Mine.X, Mine.Y)) == Builder->GetRoomOfTile(FIntPoint(Its.X, Its.Y));
}

AMyCharacter* UAutoTargetComponent::Pick(const AMyCharacter& Player, bool bAheadOnly, const FAssAbilityDefinition* Move) const
{
	const FVector2D Held = Player.GetHeldDirection();
	if (bAheadOnly && Held.IsNearlyZero()) return nullptr;
	FVector From = Player.GetActorLocation();
	if (bAheadOnly) From += FVector(Held.GetSafeNormal() * Ahead, 0.0);
	double Nearest = bAheadOnly ? AheadRadius : Range;
	AMyCharacter* Best = nullptr;
	for (TActorIterator<AMyCharacter> Enemy(GetWorld()); Enemy; ++Enemy)
	{
		const double Distance = FVector::Dist2D(From, Enemy->GetActorLocation());
		if (Distance > Nearest || !CanTarget(Player, *Enemy) || (Move && !UAssCombatLibrary::CanReach(*Move, *Enemy))) continue;
		Nearest = Distance;
		Best = *Enemy;
	}
	return Best;
}

AMyCharacter* UAutoTargetComponent::FindTargetFor(const FAssAbilityDefinition& Move) const
{
	const AMyCharacter* Player = GetPlayer();
	AMyCharacter* Chosen = Target.Get();
	if (!Player || !Chosen || UAssCombatLibrary::CanReach(Move, Chosen)) return Chosen;
	AMyCharacter* Other = Pick(*Player, true, &Move);
	if (!Other) Other = Pick(*Player, false, &Move);
	return Other ? Other : Chosen;
}

UAutoTargetComponent::EFloor UAutoTargetComponent::FindFloor(const AMyCharacter& Player, const FVector& Point, double& OutZ) const
{
	const double Feet = Player.GetActorLocation().Z - Player.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	FHitResult Hit;
	// from as high as a jump gets to as far down as one could get back up from; a trace that starts inside something met a wall
	const FVector Top(Point.X, Point.Y, Feet + LedgeHeight.Y + 10.0), Bottom(Point.X, Point.Y, Feet - LedgeHeight.Y - 10.0);
	if (!GetWorld()->LineTraceSingleByObjectType(Hit, Top, Bottom, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(NAME_None, false, &Player))) return EFloor::Gap;
	OutZ = Hit.ImpactPoint.Z - Feet;
	return Hit.bStartPenetrating ? EFloor::Wall : EFloor::Floor;
}

bool UAutoTargetComponent::HasRoom(const AMyCharacter& Player, const FVector& Point) const
{
	// a little smaller and higher than he is, as he may stand against a wall or on a slope
	const UCapsuleComponent* Capsule = Player.GetCapsuleComponent();
	const FCollisionShape Body = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius() - 2.f, Capsule->GetScaledCapsuleHalfHeight() - 2.f);
	return !GetWorld()->OverlapAnyTestByObjectType(Point + FVector(0.0, 0.0, 5.0), FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), Body, FCollisionQueryParams(NAME_None, false, &Player));
}

TOptional<FVector> UAutoTargetComponent::FindLedge(const AMyCharacter& Player, const FVector& Direction, double& OutDistance) const
{
	const double Step = 25.0, Room = 2.0 * Player.GetCapsuleComponent()->GetScaledCapsuleRadius();
	const FVector From = Player.GetActorLocation();
	bool bGap = false;
	double Last = 0.0;  // how high the floor was a step before: stairs rise a little at a time, and are walked up
	// a gap it can't clear: up to its edge, not into it
	auto Edge = [&]() { return bGap ? TOptional<FVector>(From + Direction * FMath::Max(OutDistance - Room, 0.0)) : TOptional<FVector>(); };
	for (double Way = Step; Way <= LeapReach; Way += Step)
	{
		double Z = 0.0;
		const EFloor Floor = FindFloor(Player, From + Direction * Way, Z);
		if (Floor == EFloor::Wall) return Edge();
		const bool bUp = Floor == EFloor::Floor && Z - Last >= LedgeHeight.X;
		Last = Z;
		if (!bGap && !bUp && Floor == EFloor::Floor)
		{
			if (Way >= LedgeReach) return {};
			continue;
		}
		if (!bGap) OutDistance = Way;
		bGap |= Floor == EFloor::Gap;
		if (Floor == EFloor::Gap) continue;
		// it lands a body's width past the edge, on the same floor
		double There = 0.0;
		const FVector Landing = From + Direction * (Way + Room);
		return FindFloor(Player, Landing, There) == EFloor::Floor && FMath::Abs(There - Z) < LedgeHeight.X ? TOptional<FVector>(Landing + FVector(0.0, 0.0, There)) : Edge();
	}
	return Edge();
}

FJumpOrDash UAutoTargetComponent::ChooseJumpOrDash(FVector2D Held) const
{
	FJumpOrDash Out;
	const AMyCharacter* Player = GetPlayer();
	if (!Player) return Out;
	const AMyCharacter* Enemy = Target.Get();
	const FVector Ground(1.0, 1.0, 0.0);
	const FVector ToEnemy = Enemy ? (Enemy->GetActorLocation() - Player->GetActorLocation()) * Ground : FVector::ZeroVector;
	const FVector Way = FVector(Held, 0.0).GetSafeNormal();
	const bool bToward = Enemy && (Way.IsZero() || (Way | ToEnemy.GetSafeNormal()) >= TowardTarget);
	// what is ahead first: held toward, or looked at with no enemy to jump at. An enemy standing before it comes first
	if (!Way.IsZero() || !Enemy)
	{
		double Distance = 0.0;
		const TOptional<FVector> Landing = FindLedge(*Player, Way.IsZero() ? Player->GetActorForwardVector().GetSafeNormal2D() : Way, Distance);
		if (Landing && !(bToward && ToEnemy.Size() < Distance)) return { true, Landing };
	}
	if (!bToward) return Out;
	Out.bJump = true;
	// before the enemy; not on something beside it that is higher or lower than where it stands: then next to it, the
	// nearest side first
	const FVector Here = Player->GetActorLocation(), Back = -ToEnemy.GetSafeNormal();
	double Z = 0.0, Its = 0.0;
	if (ToEnemy.Size() - LandingGap <= LeapReach && FindFloor(*Player, Here + ToEnemy, Its) == EFloor::Floor)
	{
		for (const double Turn : { 0.0, 45.0, -45.0, 90.0, -90.0, 135.0, -135.0, 180.0 })
		{
			// already nearer than that: it jumps where it is
			const double Gap = Turn == 0.0 ? FMath::Min(double(LandingGap), ToEnemy.Size()) : LandingGap;
			const FVector Side = Here + ToEnemy + Back.RotateAngleAxis(Turn, FVector::UpVector) * Gap;
			if (FindFloor(*Player, Side, Z) != EFloor::Floor || FMath::Abs(Z - Its) >= LedgeHeight.X || !HasRoom(*Player, Side + FVector(0.0, 0.0, Z))) continue;
			Out.Landing = Side + FVector(0.0, 0.0, Z);
			return Out;
		}
	}
	const FVector Landing = Here - Back * FMath::Clamp(ToEnemy.Size() - LandingGap, 0.0, double(LeapReach));
	if (FindFloor(*Player, Landing, Z) == EFloor::Floor) Out.Landing = Landing + FVector(0.0, 0.0, Z);
	return Out;
}

#if WITH_EDITOR
FString UAutoTargetComponent::DescribeJumpOrDashForTest(FVector2D Held) const
{
	const FJumpOrDash Does = ChooseJumpOrDash(Held);
	return !Does.bJump ? FString(TEXT("dash")) : Does.Landing ? FString::Printf(TEXT("jump %.0f %.0f"), Does.Landing->X, Does.Landing->Y) : FString(TEXT("jump"));
}

void UAutoTargetComponent::PressJumpOrDashForTest(FVector2D Held)
{
	if (AMyPlayerController* Controller = GetOwner<AMyPlayerController>()) Controller->PressJumpOrDash(Held);
}

FVector UAutoTargetComponent::GetRingForTest() const
{
	return Ring && !Ring->IsHidden() ? Ring->GetActorLocation() : FVector::ZeroVector;
}
#endif

void UAutoTargetComponent::ShowRing()
{
	const AMyCharacter* Enemy = Target.Get();
	if (!Enemy || !RingMesh || !RingMaterial)
	{
		if (Ring) Ring->SetActorHiddenInGame(true);
		return;
	}
	if (!Ring)
	{
		FActorSpawnParameters Params;
		Params.ObjectFlags |= RF_Transient;
		Ring = GetWorld()->SpawnActor<AStaticMeshActor>(Params);
		if (!Ring) return;
		Ring->SetMobility(EComponentMobility::Movable);
		UStaticMeshComponent* Mesh = Ring->GetStaticMeshComponent();
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCastShadow(false);
		Mesh->SetStaticMesh(RingMesh);
		Mesh->SetMaterial(0, RingMaterial);
		Ring->SetActorScale3D(FVector(RingWidth / 100.f));
	}
	// on the floor, whatever its body does over it
	FVector At = Enemy->GetActorLocation() - FVector(0.0, 0.0, Enemy->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	FHitResult Hit;
	if (GetWorld()->LineTraceSingleByObjectType(Hit, At + FVector(0.0, 0.0, 50.0), At - FVector(0.0, 0.0, 1000.0), FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(NAME_None, false, Enemy))) At = Hit.ImpactPoint;
	Ring->SetActorLocation(At + FVector(0.0, 0.0, 3.0));
	Ring->SetActorHiddenInGame(false);
}
