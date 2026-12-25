// Who the player's moves go at, and what the touch controls' one button for jump and dash does: both as in the user's
// Aspect of Time. On the player's controller.
//
// The target: with a direction held, the enemy nearest to a point ahead that way; with none there, or nothing held, the
// nearest one in the room. It is looked for again a few times a second, so it doesn't flicker between two, and never
// changes in the middle of a move. A ring on the floor shows it, and every move the player starts goes at it.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AutoTargetComponent.generated.h"

struct FAssAbilityDefinition;
class AMyCharacter;

// What the one button for jump and dash does now
struct FJumpOrDash
{
	bool bJump = false;
	// A jump's own way across the floor, to where it is to land; not set: it goes as he was going
	TOptional<FVector> Landing;
};

UCLASS()
class MYGAME_API UAutoTargetComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UAutoTargetComponent();
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Off, there is no target and a move goes where the player looks. */
	UFUNCTION(BlueprintCallable, Category = "Auto Target")
	void SetAutoTarget(bool bOn);
	UFUNCTION(BlueprintPure, Category = "Auto Target")
	bool IsOn() const { return bAutoTarget; }
	UFUNCTION(BlueprintPure, Category = "Auto Target")
	AMyCharacter* GetTarget() const { return Target.Get(); }

	/** Whom this move goes at: the target, or another by the same rules when its hits don't reach the target (a plain punch
	 *  and an enemy on the floor). */
	AMyCharacter* FindTargetFor(const FAssAbilityDefinition& Move) const;

	/** Jump or dash, with this direction held: up onto what is ahead or over a gap there, else at the target; a dash with no
	 *  target, or with a direction held that isn't toward it. */
	FJumpOrDash ChooseJumpOrDash(FVector2D Held) const;

#if WITH_EDITOR
	/** PIE test hook: what the one button does with this direction held ("dash", "jump", or "jump x y", where it is to land). */
	UFUNCTION(BlueprintCallable, Category = "Testing")
	FString DescribeJumpOrDashForTest(FVector2D Held) const;
	/** PIE test hook: presses it. */
	UFUNCTION(BlueprintCallable, Category = "Testing")
	void PressJumpOrDashForTest(FVector2D Held);
	/** PIE test hook: where the ring is; zero while none shows. */
	UFUNCTION(BlueprintCallable, Category = "Testing")
	FVector GetRingForTest() const;
#endif

	/** How far away an enemy can be the target. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Auto Target")
	float Range = 1500.f;
	/** The point ahead, in the direction held, and how near it an enemy comes before a nearer one elsewhere. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Auto Target")
	float Ahead = 300.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Auto Target")
	float AheadRadius = 300.f;
	/** Seconds between two looks for a nearer one. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Auto Target")
	float RetargetTime = 0.3f;
	/** The ring under the target, a flat mesh a meter wide, and its width. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Auto Target")
	TObjectPtr<UStaticMesh> RingMesh;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Auto Target")
	TObjectPtr<UMaterialInterface> RingMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Auto Target")
	float RingWidth = 150.f;

	/** How far a jump of the one button goes at most, and how far before the target it lands: where the punch down from it reaches. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Jump or dash")
	float LeapReach = 600.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Jump or dash")
	float LandingGap = 90.f;
	/** The direction held is toward the target when its cosine to it is at least this. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Jump or dash")
	float TowardTarget = 0.5f;
	/** How near a gap in the floor, or something to jump up onto, has to be: as far as a dash would go. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Jump or dash")
	float LedgeReach = 330.f;
	/** The lowest and the highest step up it jumps onto: a lower one is walked up. A drop deeper than the highest is a gap. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Jump or dash")
	FVector2D LedgeHeight = FVector2D(60.0, 200.0);

private:
	AMyCharacter* GetPlayer() const;
	// Alive, against the player, in the room he is in and within Range
	bool CanTarget(const AMyCharacter& Player, AMyCharacter* Enemy) const;
	AMyCharacter* Pick(const AMyCharacter& Player, bool bAheadOnly, const FAssAbilityDefinition* Move) const;
	// The floor under a point: how much higher than his, or none he could jump up onto or back from (a gap, or a wall)
	enum class EFloor : uint8 { Floor, Gap, Wall };
	EFloor FindFloor(const AMyCharacter& Player, const FVector& Point, double& OutZ) const;
	// Whether he fits there, his center at Point: not half inside a wall or something high beside it
	bool HasRoom(const AMyCharacter& Player, const FVector& Point) const;
	// Where a jump lands past the first gap or on the first step up in Direction, or at the edge of a gap too wide for it;
	// not set: there is neither near enough
	TOptional<FVector> FindLedge(const AMyCharacter& Player, const FVector& Direction, double& OutDistance) const;
	void ShowRing();

	bool bAutoTarget = true;
	TWeakObjectPtr<AMyCharacter> Target;
	float TimeToRetarget = 0.f;
	UPROPERTY()
	TObjectPtr<class AStaticMeshActor> Ring;
};
