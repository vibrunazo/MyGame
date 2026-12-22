#include "MyPatternDriver.h"
#include "MyCharacter.h"
#include "MyAIController.h"
#include "MyPatternAsset.h"
#include "Level/RunSubsystem.h"
#include "GameplayEffect.h"
#include "AIController.h"
#include "AbilitySystemComponent.h"
#include "AssAttributeSet.h"

namespace
{
	AMyCharacter* Mine(const ACharacter* Character)
	{
		return const_cast<AMyCharacter*>(Cast<AMyCharacter>(Character));
	}
}

float UMyPatternDriver::GetHealthFraction(const ACharacter* Character) const
{
	AMyCharacter* Char = Mine(Character);
	const UAbilitySystemComponent* Abilities = Char ? Char->GetAbilitySystemComponent() : nullptr;
	if (!Abilities) return 1.f;
	const float Max = Abilities->GetNumericAttribute(UAssAttributeSet::GetMaxHealthAttribute());
	return Max > 0.f ? Abilities->GetNumericAttribute(UAssAttributeSet::GetHealthAttribute()) / Max : 1.f;
}

bool UMyPatternDriver::CanAct(const ACharacter* Character) const
{
	AMyCharacter* Char = Mine(Character);
	return !Char || Char->HasControl();
}

bool UMyPatternDriver::CanMove(const ACharacter* Character) const
{
	AMyCharacter* Char = Mine(Character);
	return !Char || Char->HasMoveControl();
}

ACharacter* UMyPatternDriver::GetTarget() const
{
	const AMyAIController* Controller = Cast<AMyAIController>(GetController());
	return Controller && Controller->IsGettingDown() ? nullptr : Super::GetTarget();
}

bool UMyPatternDriver::IsFightOn() const
{
	// The tree idles with no target, and forgets a dead one
	const ACharacter* Target = GetPatternTarget();
	return Target && !IsDown(Target);
}

void UMyPatternDriver::SetPace(ACharacter* Self, float Multiplier)
{
	// The tree's Walk (the passive branch's walk to its spot) and NoWalk (the attack branch): a walk is any pace under 1
	if (AMyCharacter* Char = Mine(Self)) Char->SetWalking(Multiplier < 1.f);
}

int32 UMyPatternDriver::CountArenaFact(const FGameplayTag& Tag) const
{
	// The plugin's arena facts are this floor's facts (URunSubsystem)
	return URunSubsystem::CountFact(GetController(), Tag);
}

UClass* UMyPatternDriver::LoadPhaseEffect(FName Name) const
{
	// The pattern asset's own list: the phases name their effects, the asset says which classes they are
	const AMyAIController* Controller = Cast<AMyAIController>(GetController());
	const UMyPatternAsset* Asset = Controller ? Controller->Pattern.Get() : nullptr;
	const TSubclassOf<UGameplayEffect>* Found = Asset ? Asset->PhaseEffects.Find(Name) : nullptr;
	return Found ? Found->Get() : nullptr;
}

void UMyPatternDriver::Announce(const FAssPatternEvent& Event, ACharacter* Self)
{
#if WITH_EDITOR
	// The tests' log of what the pattern decided (AMyAIController::GetPatternLogForTest)
	// (capitals: the tags dump reads the lowercase word, quoted, as a use of the gameplay tag of that name)
	static const TCHAR* Kinds[] = { TEXT("Phase"), TEXT("Tactic"), TEXT("Combo"), TEXT("Command") };
	const FString Why = Event.Reason == EAssPatternReason::None ? FString() : FString::Printf(TEXT(" [%s]"), *UEnum::GetDisplayValueAsText(Event.Reason).ToString());
	if (Log.Num() >= 512) Log.RemoveAt(0, 64);
	Log.Add(FString::Printf(TEXT("%.3f %s %s%s"), PatternTime(), Kinds[static_cast<int32>(Event.EventKind)], *Event.Name.ToString(), *Why));
#endif
	// A command begun (not one skipped or failed: those carry a reason); a combo or a phase cut ends what it was doing
	if (Event.EventKind == EAssPatternEventKind::Command && Event.Reason == EAssPatternReason::None)
	{
		LastCommand = Event.Index;
		LastCommandFrame = GFrameCounter;
	}
	else if (Event.EventKind == EAssPatternEventKind::Combo && Event.Reason != EAssPatternReason::None)
	{
		LastCommand = -1;
	}
}

void UMyPatternDriver::SetFacing(EAssFacing Facing)
{
	AAIController* Controller = GetController();
	ACharacter* Self = GetSelf();
	if (!Controller || !Self) return;
	if (Facing == EAssFacing::Target)
	{
		// FocusPlayer: the controller looks at the target and the character turns with it
		Controller->SetFocus(GetPatternTarget());
		Self->bUseControllerRotationYaw = true;
		return;
	}
	// ResetFocus: no focus, the character turns as it moves (the tree also clears it while control is lost, as each pass
	// restarts through the attack branch's first tasks)
	Controller->ClearFocus(EAIFocusPriority::Gameplay);
	Self->bUseControllerRotationYaw = false;
}
