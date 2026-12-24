#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineTypes.h"
#include "GameplayAbilitySpecHandle.h"
#include "GameplayTagContainer.h"
#include "KnockdownComponent.generated.h"

class AMyCharacter;
class UAssAbilitySystemComponent;
class UAnimMontage;
class UAssAbilityTemplate;
struct FGameplayEventData;

UENUM(BlueprintType)
enum class EKnockdownState : uint8
{
	/** On its feet. */
	None,
	/** Knocked off its feet, not on the floor yet. */
	Falling,
	/** Lying on the floor. */
	Down,
	/** Getting up: plainly, or with one of its two moves. */
	GettingUp
};

UENUM(BlueprintType)
enum class EGetUp : uint8
{
	/** It simply stands up. */
	Plain,
	/** The rising attack, which clears the space around it. */
	Attack,
	/** A roll to a better place. */
	Roll
};

/**
 * Knocks its character off its feet (issue #52): it falls, lies on the floor and gets up. What knocks down is the
 * plugin's: a hit that empties the character's Poise (Ass.Event.Staggered), a stun taking one point (DA_CombatRules) and a
 * knockdown move all of it (its payload's Poise part). A character with no Max Poise is never knocked down.
 *
 * From the floor until it's on its feet again it owns Ass.Layer.Down, so only the hits that name that layer reach it, and
 * those only do damage: no stun, push or launch moves it, so nobody can be held on the floor. No stun lands on it in the
 * air either (its Stun Armor), but a launch does: that is a juggle.
 */
UCLASS(ClassGroup = Combat)
class MYGAME_API UKnockdownComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UKnockdownComponent();

	/** Thrown back, up to the pose it keeps until it lands. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown)
	TObjectPtr<UAnimMontage> FallMontage;
	/** Its back hits the floor, up to the pose it lies in. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown)
	TObjectPtr<UAnimMontage> LandMontage;
	/** From lying to standing: the plain way up. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown)
	TObjectPtr<UAnimMontage> GetUpMontage;
	/** The two moves to get up with, granted to the character by this component. None: it only stands up plainly. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown)
	TSoftObjectPtr<UAssAbilityTemplate> RisingAttack;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown)
	TSoftObjectPtr<UAssAbilityTemplate> RisingRoll;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown)
	TObjectPtr<class USoundBase> LandSound;
	/** How a hit that doesn't launch throws it when it knocks down: away from the attacker (X) and up (Z), in cm/s. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown)
	FVector ThrowBack = FVector(300.f, 0.f, 330.f);
	/** Seconds attacks still reach it in the air after it was knocked down (a juggle); then only what reaches the floor. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown, meta = (ClampMin = "0.0"))
	float AirHitTime = 2.5f;
	/** Seconds on the floor before it can choose how to get up. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown, meta = (ClampMin = "0.0"))
	float MinDownTime = 0.3f;
	/** Seconds on the floor before it stands up on its own. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown, meta = (ClampMin = "0.0"))
	float MaxDownTime = 1.0f;
	/** The stagger meter: seconds with no stun after which all its Poise is back. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown, meta = (ClampMin = "0.0"))
	float RecoverTime = 2.0f;
	/** A button pressed this many seconds before it landed still counts. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = Knockdown, meta = (ClampMin = "0.0"))
	float PressMemory = 0.25f;
	/** The limbs that hang loose from the fall until it gets up (a move to get up with starts with none): each of these
	 *  bones and all below it is moved by the physics, the rest of the body by the animation. Only for looks: a hit measures
	 *  the capsule. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Knockdown|Loose limbs")
	TArray<FName> LooseBones = { TEXT("upperarm_l"), TEXT("upperarm_r"), TEXT("calf_l"), TEXT("calf_r") };
	/** The parts of a loose limb that keep the animation's angle to it: loose ankles roll the feet's toes into the floor. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Knockdown|Loose limbs")
	TArray<FName> StiffBones = { TEXT("foot_l"), TEXT("foot_r") };
	/** How much of a loose limb's pose is the physics', the rest the animation's. 0: no limb hangs loose. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Knockdown|Loose limbs", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float LooseWeight = 1.f;
	/** Seconds from the animation's pose to the loose one, and back as it gets up. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Knockdown|Loose limbs", meta = (ClampMin = "0.01"))
	float LooseBlendTime = 0.15f;

	/** Grants the moves and listens for the hits that knock down. */
	void Begin(UAssAbilitySystemComponent* InAbilitySystem);

	/**
	 * How it wants to get up, as soon as it can. Direction: where a roll goes when no direction is held (none: backwards).
	 * False when it isn't falling or lying, so whatever asked goes on as usual.
	 */
	UFUNCTION(BlueprintCallable, Category = Knockdown)
	bool RequestGetUp(EGetUp How, FVector2D Direction = FVector2D::ZeroVector);

	/** Back to normal at once: on its feet, or dead. */
	void Stop();

	UFUNCTION(BlueprintPure, Category = Knockdown)
	EKnockdownState GetState() const { return State; }
	bool IsKnockedDown() const { return State != EKnockdownState::None; }

	/** A frame of it, from the character's own tick: a tick of the component's, switched on and off, would come before the
	 *  character's movement in one run and after it in another. */
	void Advance(float DeltaTime);

private:
	void OnStaggered(const FGameplayEventData* Event);
	void OnPoiseChanged(const struct FOnAttributeChangeData& Change);
	void Recover();
	void Land();
	void GetUp();
	/** The stagger ends, and with it the plugin fills Poise again. */
	void EndStagger();
	/** Only hits meant for the floor reach it, and none of them moves it. */
	void SetOutOfReach();
	void Give(const FGameplayTag& Tag);
	void Face(const FVector& Direction) const;
	/** How loose its limbs hang: 0 the animation's pose, 1 all of LooseWeight. */
	void SetLoose(float Amount);
	float Play(UAnimMontage* Montage) const;
	AMyCharacter* GetChar() const;

	UPROPERTY()
	TObjectPtr<UAssAbilitySystemComponent> AbilitySystem;
	EKnockdownState State = EKnockdownState::None;
	// In the character's own time, which a hit pause stops: since the state began, and since it was knocked down
	float StateTime = 0.f;
	float KnockedTime = 0.f;
	bool bThrown = false;
	// A hit emptied the Poise of a character no stun stops: nothing happens but the refill, on the next frame
	bool bRefused = false;
	TOptional<EGetUp> Wanted;
	float WantedAt = 0.f;
	FVector2D WantedDirection = FVector2D::ZeroVector;
	// How it is getting up: a move while it runs, or the plain way for this long
	FGameplayAbilitySpecHandle RisingMove;
	float StandUpTime = 0.f;
	FTimerHandle RecoverTimer;
	// How loose the limbs hang now, and the mesh's own collision, which the physics needs changed meanwhile
	float Loose = 0.f;
	TEnumAsByte<ECollisionEnabled::Type> MeshCollision = ECollisionEnabled::QueryOnly;
	// The status tags this component gave
	FGameplayTagContainer Given;
};
