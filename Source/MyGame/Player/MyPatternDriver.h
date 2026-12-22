#pragma once

#include "CoreMinimal.h"
#include "AssPatternDriver.h"
#include "MyPatternDriver.generated.h"

/**
 * The plugin's pattern driver as MyGame's enemies read the world (Ass Step 7; the survey's answers): health from the
 * attribute set, control and move control from the character (the tree's HasControl and HasMoveControl decorators), no
 * stagger of its own (MyGame's hit stun takes control away), the fight on while the target lives, a move's pace as the
 * walk the tree's Walk and NoWalk tasks set, and facing as its FocusPlayer and ResetFocus tasks set it.
 */
UCLASS(ClassGroup = AI)
class MYGAME_API UMyPatternDriver : public UAssPatternDriver
{
	GENERATED_BODY()

public:
	/** The target the pattern fights, or none before the enemy aggroes. */
	ACharacter* GetPatternTarget() const { return Super::GetTarget(); }

	/** The command the pattern last began (its index in the definition's commands), or -1, and the frame it began in. */
	int32 GetLastCommand() const { return LastCommand; }
	uint64 GetLastCommandFrame() const { return LastCommandFrame; }

	/**
	 * What the pattern announced since it started, in order, for the tests: one line each, "<seconds since it started>
	 * <Phase|Tactic|Combo|Command> <name> [<why it was cut, skipped or failed>]". The last 512 are kept; empty outside the editor.
	 */
	const TArray<FString>& GetLog() const { return Log; }

protected:
	void Announce(const FAssPatternEvent& Event, ACharacter* Self) override;
	/** None while the enemy walks off a ledge (AMyAIController::IsGettingDown): the pattern rests as with nobody to fight,
	 *  its held key and its token let go, and carries on once it has landed. */
	ACharacter* GetTarget() const override;
	float GetHealthFraction(const ACharacter* Character) const override;
	bool IsStaggered(const ACharacter* Character) const override { return false; }
	bool CanAct(const ACharacter* Character) const override;
	bool CanMove(const ACharacter* Character) const override;
	bool IsFightOn() const override;
	void SetPace(ACharacter* Self, float Multiplier) override;
	void SetFacing(EAssFacing Facing) override;
	UClass* LoadPhaseEffect(FName Name) const override;
	int32 CountArenaFact(const FGameplayTag& Tag) const override;

private:
	int32 LastCommand = -1;
	uint64 LastCommandFrame = 0;
	TArray<FString> Log;
};
