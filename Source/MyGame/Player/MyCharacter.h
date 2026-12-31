// Copyright 1998-2019 Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "ReportDeath.h"
#include "../Abilities/MyAttributeSet.h"
#include "../Abilities/MyCombatAttributes.h"
#include "../MyBlueprintFunctionLibrary.h"
#include "../Abilities/IGetHit.h"
#include "AssCombatant.h"
#include "AssProjectileSpawner.h"
#include "AssAbilitySlots.h"

#include "GameFramework/Character.h"
#include "AbilitySystemInterface.h"
#include "GameplayEffectTypes.h"
#include "MyCharacter.generated.h"


//DECLARE_DYNAMIC_MULTICAST_SPARSE_DELEGATE_OneParam(FHealthUpdateSignature, AMyCharacter, OnUpdatedHealth, float, NewHealth );

//DECLARE_DYNAMIC_MULTICAST_SPARSE_DELEGATE_OneParam(FDieSignature, AMyCharacter, OnDieDelegate, AMyCharacter*, WhoDied);
//DECLARE_MULTICAST_DELEGATE_OneParam(FDieSignature, AMyCharacter*);




// What an effect lends a character's punches: the trail they leave and the sound of the weak ones
USTRUCT()
struct FPunchLook
{
	GENERATED_BODY()

	UPROPERTY()
	TWeakObjectPtr<UObject> Source;
	UPROPERTY()
	TObjectPtr<class UNiagaraSystem> Slash;
	UPROPERTY()
	TObjectPtr<class USoundBase> Woosh;
};

UCLASS(config=Game)
class AMyCharacter : public ACharacter, public IAbilitySystemInterface, public IAssCombatant, public IGetHit, public IAssProjectileSpawner, public IReportDeath, public IAssAbilitySlots
{
	GENERATED_BODY()

	/** Camera boom positioning the camera behind the character */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Camera, meta = (AllowPrivateAccess = "true"))
	class USpringArmComponent* CameraBoom;

	/** Follow camera */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Camera, meta = (AllowPrivateAccess = "true"))
	class UCameraComponent* FollowCamera;
public:
	AMyCharacter();

	void Tick(float DeltaSeconds) override;
	void Jump() override;
	/** In the middle of an attack that hasn't hit: a jump can't cut it, one that has hit gives way to a jump (issue #39). */
	bool IsHeldByAttack() const;
	void FellOutOfWorld(const UDamageType& dmgType) override;
	void OnConstruction(const FTransform& Transform) override;
	void MoveBlockedBy(const FHitResult& Impact) override;
	void PossessedBy(AController* NewController) override;

	virtual void SetDefaultProperties();
	// Gives a grant unless its template is granted already (one grant per template, as one spec per class before)
	void GiveGrant(const FAssAbilityGrant& Grant);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void LearnAbility(FAssAbilityGrant Ability);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void LearnAbilities(TArray<FAssAbilityGrant> NewAbilities);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void FindAndRemoveOverlappingAbilities(FAssAbilityGrant Ability);
	// Air moves carry activate.flyingattack in their definition's identity (and are blocked on the ground); everything
	// else is a ground move
	static bool IsAirAbility(const TSoftObjectPtr<UAssAbilityTemplate>& Template);
	// The grant of this template on this character's component, or an invalid handle
	FGameplayAbilitySpecHandle FindGrant(const TSoftObjectPtr<UAssAbilityTemplate>& Template) const;
#if WITH_EDITOR
	// PIE test hook: sets an attribute's base value through the ability system (modifiers and damage see it)
	UFUNCTION(BlueprintCallable, Category = "Testing")
	void SetAttributeBaseForTest(FGameplayAttribute Attribute, float Value);
	// PIE test hooks: the character's gameplay tags, and the abilities active right now (their templates' names)
	UFUNCTION(BlueprintCallable, Category = "Testing")
	TArray<FString> GetTagsForTest() const;
	UFUNCTION(BlueprintCallable, Category = "Testing")
	TArray<FString> GetActiveAbilitiesForTest() const;
	// PIE test hook: starts this character's grant of a template, as an AI or a trigger would
	UFUNCTION(BlueprintCallable, Category = "Testing")
	bool ActivateTemplateForTest(UAssAbilityTemplate* Template);
#endif
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void SetAbilityKeyDown(uint8 Index, bool IsKeyDown);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool GetAbilityKeyDown(uint8 Index);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void ActivateAbilityByInput(uint8 Index);
	// Movement input for this frame from the controller's move action: X = forward (world +X), Y = right (world +Y)
	void SetMoveInput(FVector2D Value);
	/** Jumps so that it lands at Point, facing it: the direction held doesn't steer it on the way. */
	void JumpTo(const FVector& Point);
	/** The direction held on the keys or the stick, in the world: zero with none. */
	FVector2D GetHeldDirection() const { return FVector2D(ForwardAxis, RightAxis); }
	// Dashes towards Direction (world X/Y; zero keeps the current facing) by sending event.dash to the ability system
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void Dash(FVector2D Direction);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void UpdateHealthBar();
	/*UPROPERTY(BlueprintAssignable, Category="Abilities")
	FHealthUpdateSignature OnUpdatedHealth;*/
	// The AI controller's perception saw SeenPawn (players only)
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void OnPawnSeen(APawn* SeenPawn);
	TSubclassOf<class UCameraShakeBase> GetCamShake();
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool HasControl() override;
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool HasMoveControl() override;
	void FaceRotation(FRotator NewControlRotation, float DeltaTime = 0.f) override;
	void PlayHitCameraShake(float Strength) override;
	void PlayHitStunMontage() override;
	UFUNCTION(BlueprintCallable, Category = Abilities)
	class UMyGameInstance* GetMyGameInstance();
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void SetBodyColor(FLinearColor NewColor);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void ResetBodyColor();
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void SetGlow(float NewGlow);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void ResetGlow();
	UFUNCTION()
	void SetAggroTarget(APawn* NewTarget);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void SetIsInCombat(bool NewState);
	void EnterCombat() override { SetIsInCombat(true); }
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool IsInCombat();
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void SetRunning(bool NewState);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool IsRunning();
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void SetWalking(bool NewState);
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool IsWalking();
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool IsProjectileImmune() override;

	//UPROPERTY(BlueprintAssignable, Category="Abilities")
	FDieSignature& GetReportDeathDelegate() override;
	FDieSignature OnDieDelegate;

	FActiveGameplayEffectHandle OnGetHitByEffect(FGameplayEffectSpecHandle NewEffect) override;
	UFUNCTION(BlueprintImplementableEvent, Category = Abilities)
	void OnDamagedBP(AActor* SourceActor);
	void OnDamaged(AActor* SourceActor, float Damage, FGameplayEffectSpec Effect) override;
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void OnDie() override;
	UFUNCTION(BlueprintCallable, Category = Abilities)
	bool IsAlive() override;
	uint8 GetTeam() override;
	UMyCombatAttributes* GetAttributes() override;
	FTransform GetProjectileSpawn(const FAssHit& Hit) override;
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void AddItemToInventory(class UItemDataAsset* NewItem) override;
	UFUNCTION(BlueprintCallable, BlueprintPure, Category = Abilities)
	AActor* GetTargetEnemy() override;
	UFUNCTION(BlueprintCallable, Category = Abilities)
	void SetTargetEnemy(AActor* NewTarget) override;
	UPrimitiveComponent* GetTargetDetection() override;
	// PunchSlash, or what an effect on it lends the punches, and KickSlash
	UNiagaraSystem* GetSlashEffect(EAssSlashKind Kind) override;
	/** The punches leave Slash behind them and the weak ones sound like Woosh until Source takes that back; the last to
	 * lend counts, and either may be none (issue #9). */
	void LendPunchLook(UObject* Source, UNiagaraSystem* Slash, USoundBase* Woosh);
	void TakeBackPunchLook(const UObject* Source);
	UFUNCTION(BlueprintPure, Category = NiagaraSystem)
	UNiagaraSystem* GetPunchSlash() const;
	UFUNCTION(BlueprintPure, Category = "Woosh Sound")
	USoundBase* GetPunchWeakWoosh() const;
	// the punches' sounds are PunchWeakWoosh (or what an effect lends) and PunchStrongWoosh; the kicks play their notify's own
	bool GetStrikeSound(EAssSoundKind Kind, USoundBase*& OutSound) override;
	// GA_Summon's graph: the spawner in this tile's box farthest from the target spawns; none with no target or spawner
	bool Summon(const struct FAssSummon& Summon) override;
	// IAssAbilitySlots, for the plugin's pattern driver (Ass Step 7): a slot is an input number. Holding it is the key held
	// down, which Tick fires again whenever it can start (as the tree's Attack task held it); the rest is the combat
	// component's, over the same grants
	EAssSlotStart StartSlot(int32 Slot) override;
	void HoldSlot(int32 Slot) override { SetAbilityKeyDown(static_cast<uint8>(Slot), true); }
	void ReleaseSlot(int32 Slot) override { SetAbilityKeyDown(static_cast<uint8>(Slot), false); }
	bool IsSlotHeld(int32 Slot) const override { return IsAbilityKeyDown.IsValidIndex(Slot) && IsAbilityKeyDown[Slot]; }
	void CancelSlot(int32 Slot, EAssAbilityEnd Reason) override;
	FAssSlotState GetSlotState(int32 Slot) const override;
	FAssOnSlotEnded& OnSlotEnded() override;

	void ApplyAllItemEffects();
	void ApplyOneItemEffect(class UItemDataAsset* NewItem);
	void OnDelayedLaunch2();
	void OnMovementModeChanged(EMovementMode PrevMovementMode, uint8 PrevCustomMode) override;
	void OnSpeedChange(const FOnAttributeChangeData& Data);
	void OnRotSpeedChange(const FOnAttributeChangeData& Data);
	void UpdateRotationRate();
	void OnEffectApplied(UAbilitySystemComponent* SourceComp, const FGameplayEffectSpec& EffectSpec, FActiveGameplayEffectHandle ActiveEffect);
	void OnEffectRemoved(const FActiveGameplayEffect& Effect);
	void RemoveOutline();

	UAbilitySystemComponent* GetAbilitySystemComponent() const override;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Abilities, meta = (AllowPrivateAccess = "true"))
	class UAssAbilitySystemComponent* AbilitySystem;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Abilities, meta = (AllowPrivateAccess = "true"))
	class ULootComponent* LootComponent;
	// The combat mechanics (UAssCombatComponent; COMBAT.md)
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Combat, meta = (AllowPrivateAccess = "true"))
	TObjectPtr<class UAssCombatComponent> Combat;
	// Knocked down, lying and getting up (issue #52)
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Combat, meta = (AllowPrivateAccess = "true"))
	TObjectPtr<class UKnockdownComponent> Knockdown;
	// UPROPERTY(BlueprintReadOnly, Category = Abilities)
	
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	TArray<FAssAbilityGrant> Abilities;
	// UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	// TArray<FLootDrop> LootTable;
	// UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	TSubclassOf<class UCameraShakeBase> CamShakeClass;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	class ARoomCamera* CamPawnRef = nullptr;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities, meta = (tooltip = "if < 0, starts with MaxHealth, else starts with InitialHealth every level"))
	float InitialHealth = -1.f; 
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	float MaxHealth = 100.0f;
	// Physical Damage (Ass Step 11), the attack power a hit's magnitude is multiplied by
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	float Attack = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	float Defense = 1.0f;
	// Max Poise: the stuns that knock it down (issue #52), when they land less than Knockdown's Recover Time apart; a
	// knockdown move takes them all at once. 0: it can't be knocked down
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	float MaxPoise = 0.0f;
	// the walk speed at BeginPlay: Move Speed's base value
	float BaseSpeed = 350.0f;
	/** Move Speed as a multiple of the walk speed at BeginPlay (the HUD's speed stat). */
	UFUNCTION(BlueprintPure, Category = Abilities)
	float GetSpeedMultiplier() const;
	TArray<bool> IsAbilityKeyDown = { false, false, false, false, false, false, false, false};
	// UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	// TSubclassOf<class UUserWidget> HealthBarWidget;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Abilities)
	class UWidgetComponent* HealthBarComp;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Abilities)
	class UArrowComponent* SpawnArrow;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Abilities)
	class UBoxComponent* TargetDetection;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	uint8 Team = 0;
	// The dash's double tap is IA_Dash's Directional Double Tap trigger; these two only drive running:
	// holding past DoubleTapAxisDepth runs, and a quick tap in another direction within DoubleTapDelay stops it
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities, meta = (ToolTip = "Seconds between taps for a quick turn to stop running."))
	float DoubleTapDelay = 0.1f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities, meta = (ToolTip = "How far the stick must go (0..1) to count as held or tapped."))
	float DoubleTapAxisDepth = 0.6f;
	// How long do I need to press forward for, to start running
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	float TimeRequiredToRun = 1.1f;
	float TimeHoldingRun = 0.f;
	// one per material slot of the mesh: body colour and glow are set on all of them (the UE5 mannequin's body has two)
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Abilities)
	TArray<TObjectPtr<class UMaterialInstanceDynamic>> BodyMaterials;
	void SetBodyMaterialsVector(FName Parameter, const FLinearColor& Value);
	void SetBodyMaterialsScalar(FName Parameter, float Value);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = Abilities)
	FLinearColor BodyColor = FLinearColor(0.5f, 0.5f, 0.5f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TSubclassOf<class UGameplayEffect> InCombatBuff;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TSubclassOf<class UGameplayEffect> RunBuff;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TSubclassOf<class UGameplayEffect> WalkBuff;
	// UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Abilities)
	TArray<class UItemDataAsset*>* Inventory;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Abilities")
	class USoundBase* AggroSound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Abilities")
	class USoundBase* DeathSound;
	// The speed (cm/s) death throws its body's hips at: sideways at most, either way, and up. The rest of it hangs on them
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Abilities")
	FVector2D DeathThrow = FVector2D(2130.0, 5350.0);
	// How fast (cm/s) its body already flies when death throws it: up to the first it gets the whole throw, from the
	// second on none, and less and less in between (issue #23)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Abilities")
	FVector2D DeathThrowFades = FVector2D(100.0, 400.0);
	// The fastest its body flies on (cm/s): a kick's flight, not the push before it, which nothing slows down as it does the living
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Abilities")
	float MaxDeathFlight = 700.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Character Movement")
	FRotator WalkRotationRate = FRotator(0.f, 600.f, 0.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Character Movement")
	FRotator RunRotationRate = FRotator(0.f, 200.f, 0.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Character Movement")
	float WalkAccel = 9000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Character Movement")
	float RunAccel = 3000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = NiagaraSystem, meta = (ToolTip = "The niagara system to spawn for the Punch Notifiy states"))
	class UNiagaraSystem* PunchSlash;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = NiagaraSystem, meta = (ToolTip = "The niagara system to spawn for the Kick Notifiy states"))
	class UNiagaraSystem* KickSlash;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Woosh Sound", meta = (ToolTip = "The Woosh sound to play on Weak Punches"))
	USoundBase* PunchWeakWoosh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Woosh Sound", meta = (ToolTip = "The Woosh sound to play on Strong Punches"))
	USoundBase* PunchStrongWoosh;

	/** Base turn rate, in deg/sec. Other scaling may affect final turn rate. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category=Camera)
	float BaseTurnRate;

	/** Base look up/down rate, in deg/sec. Other scaling may affect final rate. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category=Camera)
	float BaseLookUpRate;
protected:
	bool CanJumpInternal_Implementation() const override;
private:
	
	void OnDelayedDeath();
	void CheckWalls();
	void UpdateRun(float DeltaSeconds);
	void TryRun(float DeltaSeconds);
	float GetInputAngle();
	void DropItems();
	
	UPROPERTY()
	TObjectPtr<UAnimMontage> GetHitMontage;
	UPROPERTY()
	TArray<FPunchLook> PunchLooks;
	float ForwardAxis = 0.0f;
	float RightAxis = 0.0f;
	bool bLeaping = false;  // on its way to where JumpTo lands
	FVector2D LeapVelocity = FVector2D::ZeroVector;  // its speed across the floor as it took off
	bool bLeapBlocked = false;  // the side of something stopped it since the last tick
	float LastInputApexTime = -990.0f;
	float LastInputZeroTime = -990.0f;
	FVector LastInputVector = FVector(0.0f, 0.0f, 0.0f);
	UPROPERTY()
	TObjectPtr<class UMyGameInstance> MyGIRef;
	FVector LastGroundLocation = FVector();
	UPROPERTY()
	AActor* TargetEnemy = nullptr;

	// float LastInputAngle = 0.0f;

protected:
	void BeginPlay() override;
	void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	void MoveRight(float Value);
	void MoveForward(float Value);
	// A held direction moves it: it has control, and isn't in a jump that has its own way
	bool CanSteer();
	void TurnAtRate(float Rate);


	//void SetOutline();
	//FTimerHandle OutlineTimer;
	/**
	 * Called via input to turn look up/down at a given rate. 
	 * @param Rate	This is a normalized rate, i.e. 1.0 means 100% of desired turn rate
	 */
	void LookUpAtRate(float Rate);

	//UPROPERTY()
	// The plugin's attributes (Ass Step 11), with MyGame's starting values and its damage and death hooks
	UPROPERTY(Category=Attributes, VisibleAnywhere, BlueprintReadOnly)
	UMyCombatAttributes* Attributes;
	// MyGame's own: Rot Speed
	UPROPERTY(Category=Attributes, VisibleAnywhere, BlueprintReadOnly)
	UMyAttributeSet* AttributeSetBase;

public:
	/** Returns CameraBoom subobject **/
	//FORCEINLINE class USpringArmComponent* GetCameraBoom() const { return CameraBoom; }
	/** Returns FollowCamera subobject **/
	//FORCEINLINE class UCameraComponent* GetFollowCamera() const { return FollowCamera; }
};

