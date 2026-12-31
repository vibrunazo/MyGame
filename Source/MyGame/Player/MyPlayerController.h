// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "../BaseController.h"
#include "../MyBlueprintFunctionLibrary.h"
#include "GameFramework/PlayerController.h"
#include "MyPlayerController.generated.h"

class UInputAction;
class UInputMappingContext;

// What the player plays with: the last one used
UENUM(BlueprintType)
enum class EPlayerDevice : uint8
{
	Keyboard,
	Gamepad,
	Touch
};

// A button and the ability slot it presses. The AI presses the same slots through the character.
USTRUCT(BlueprintType)
struct FAbilityInputBinding
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TObjectPtr<UInputAction> Action = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EInput Slot = EInput::Punch;
};

UCLASS()
class MYGAME_API AMyPlayerController : public ABaseController
{
	GENERATED_BODY()

public:
	AMyPlayerController();
	void OnCharDies(class AMyCharacter* CharRef);
	void OnDelayedCharDies(class AMyCharacter* CharRef);
	void ShowGameOver();
	void OnLevelWin(class AMyCharacter* CharRef);
	void OnDelayedLevelWin(class AMyCharacter* CharRef);
	void ShowLevelCleared();
	void OnPausePressed();
	void ShowHUD();
	void ShowLevelIntro();
	void UpdateHUD(AMyCharacter* Char);
	float GetHUDHealth();
	UFUNCTION(BlueprintCallable, Category = BaseController)
	void SetAbilityKeyDown(EInput Index, bool IsKeyDown);
	UFUNCTION(BlueprintCallable, Category = BaseController)
	bool IsAbilityKeyDown(uint8 Index);
	UFUNCTION(BlueprintCallable, Category = BaseController)
	void UpdateHUDAbilityKey(EInput Index, bool IsKeyDown, float Duration = 0.0f);
	UFUNCTION(BlueprintCallable, Category = BaseController)
	void ShowAbilityCooldown(uint8 Index, float Cooldown);
	UFUNCTION(BlueprintCallable, Category = BaseController)
	void UpdateHUDAbility(FAssAbilityGrant Ability, bool NewState);
	// Every move the character knows on the HUD (a later floor starts with carried moves, not the defaults)
	void RefreshHUDAbilities(class AMyCharacter* Char);
	UFUNCTION(BlueprintCallable, Category = BaseController)
	void SetSuperMod(bool NewState);
	UFUNCTION(BlueprintCallable, Category = BaseController)
	bool GetSuperMod();
	UFUNCTION(BlueprintCallable, Category = BaseController)
	void SetUltraMod(bool NewState);
	UFUNCTION(BlueprintCallable, Category = BaseController)
	bool GetUltraMod();
	UFUNCTION(BlueprintCallable, Category = BaseController)
	uint8 GetModValue();
	// Whether the player last used a gamepad (the HUD shows its buttons) or the keyboard (the HUD shows the keys)
	UFUNCTION(BlueprintPure, Category = Input)
	bool IsUsingGamepad() const { return Device == EPlayerDevice::Gamepad; }
	UFUNCTION(BlueprintPure, Category = Input)
	EPlayerDevice GetDevice() const { return Device; }
	// The touch controls press what keys would. The stick: X forward, Y right; zero lets go
	void HoldMove(FVector2D Value);
	// A button for a slot of the action bar: a super move's holds its modifier too
	void HoldSlot(EInput Slot, bool bHeld);
	// The touch controls' one button for jump and dash (UAutoTargetComponent::ChooseJumpOrDash), with this direction held
	void PressJumpOrDash(FVector2D Held);
	void StopJump();
	class UAutoTargetComponent* GetAutoTarget() const { return AutoTarget; }
	// The keyboard keys that press Slot as the HUD shows them ("←", "Shift + ↑", "WASD"), from the default mapping
	// context; empty if no key presses it
	UFUNCTION(BlueprintPure, Category = Input)
	FText GetKeyboardText(EInput Slot) const;
	// The local player's Enhanced Input subsystem (mapping contexts, key remapping, input injection in tests)
	UFUNCTION(BlueprintCallable, BlueprintPure, Category = Input)
	class UEnhancedInputLocalPlayerSubsystem* GetEnhancedInputSubsystem() const;
#if WITH_EDITOR
	// PIE test hook: holds an input action at Value (as a key or stick would) until called with bHeld = false
	UFUNCTION(BlueprintCallable, Category = "Testing")
	void InjectTestInput(UInputAction* Action, FVector2D Value, bool bHeld);
	// PIE test hook: switches the HUD as if the player had pressed a gamepad button (true) or a key (false)
	UFUNCTION(BlueprintCallable, Category = "Testing")
	void SetUsingGamepadForTest(bool bGamepad) { SetDevice(bGamepad ? EPlayerDevice::Gamepad : EPlayerDevice::Keyboard); }
	// PIE test hook: the input mode last set ("Game Only", "UI Only", ...); real keys and pads only reach the game in Game Only
	UFUNCTION(BlueprintCallable, Category = "Testing")
	FString GetInputModeForTest() const { return GetCurrentInputModeDebugString(); }
	// PIE test hook: a finger (0-9) at a point of the desktop, sent through Slate as a phone's: "start", "move" or "end"
	UFUNCTION(BlueprintCallable, Category = "Testing")
	void TouchForTest(int32 Finger, FVector2D Position, const FString& Phase);
	// PIE test hook: a point of a widget on the player's screen (the whole HUD's for an empty name), in the desktop's
	// pixels: Part is 0-1 across and down it. Zero if there is none
	UFUNCTION(BlueprintCallable, Category = "Testing")
	FVector2D GetScreenPointForTest(const FString& WidgetName, FVector2D Part) const;
	// PIE test hook: where a touch button's center is (None: the pause button), zero if it doesn't show
	UFUNCTION(BlueprintCallable, Category = "Testing")
	FVector2D GetTouchButtonForTest(EInput Slot) const;
#endif

	UPROPERTY()
	TObjectPtr<class AMyDefaultPawn> DefaultPawnRef;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = BaseController)
	TSubclassOf<class UMyUserWidget> GameOverWidget;
	UPROPERTY()
	TObjectPtr<class UMyUserWidget> GameOverWidgetRef;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = BaseController)
	TSubclassOf<class UMyUserWidget> LevelClearedWidget;
	UPROPERTY()
	TObjectPtr<class UMyUserWidget> LevelClearedWidgetRef;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = BaseController)
	TSubclassOf<class UMyUserWidget> PauseWidget;
	UPROPERTY()
	TObjectPtr<class UMyUserWidget> PauseWidgetRef;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = BaseController)
	TSubclassOf<class UMyHUDWidget> HUDWidget;
	UPROPERTY()
	TObjectPtr<class UMyHUDWidget> HUDWidgetRef;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = BaseController)
	TSubclassOf<class UMyUserWidget> IntroWidget;
	UPROPERTY()
	TObjectPtr<class UMyUserWidget> IntroWidgetRef;
	// Whom the player's moves go at
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = BaseController)
	TObjectPtr<class UAutoTargetComponent> AutoTarget;
	// The stick and buttons on a touch screen
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = BaseController)
	TSubclassOf<class UTouchControlsWidget> TouchControls;
	UPROPERTY()
	TObjectPtr<class UTouchControlsWidget> TouchControlsRef;
	// What the start room's floor says instead of the keys
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = BaseController)
	FText TouchInstructions;

	bool bIsLevelOver = false;
	bool bIsPaused = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TObjectPtr<UInputMappingContext> DefaultMappingContext;
	// 2D: X = forward (world +X), Y = right (world +Y)
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TObjectPtr<UInputAction> MoveAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TArray<FAbilityInputBinding> AbilityInputs;
	// Same keys as MoveAction with a Directional Double Tap trigger
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TObjectPtr<UInputAction> DashAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TObjectPtr<UInputAction> SuperModAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TObjectPtr<UInputAction> UltraModAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TObjectPtr<UInputAction> PauseAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = Input)
	TObjectPtr<UInputAction> ShowFPSAction;


private:
	TArray<bool> AbilityKeyStates = { false, false, false, false, false, false, false, false };
	bool bSuperMod = false;
	bool bUltraMod = false;
	EPlayerDevice Device = EPlayerDevice::Keyboard;
	// Switches the HUD between gamepad pictures, keyboard keys and the touch controls
	void SetDevice(EPlayerDevice NewDevice);
	// The touch controls show in place of the action bar while touch is in use and the player can act
	void ShowTouchControls();
	// The controls written on the start room's floor (the persistent map's only texts): the keys, or TouchInstructions
	void ShowInstructions(bool bTouch);
	FText KeyInstructions;
	// A jump pressed in an attack that hasn't hit waits while its button is held, as a move's press does (issue #39)
	enum class EJumpWaiting : uint8 { None, Jump, JumpOrDash };
	EJumpWaiting JumpWaiting = EJumpWaiting::None;
	// Holds an action at Value, as a key or a stick would, until called with bHeld = false
	void HoldAction(const UInputAction* Action, FVector2D Value, bool bHeld);
	void OnEnterBackground();
	// The keyboard keys mapped to Action: one key's name, or a group of letter keys in keyboard order ("WASD")
	FText KeyboardKeysText(const UInputAction* Action) const;

protected:
	void BeginPlay() override;
	// The player's character gets the attack tokens enemies on patterns take (Ass Step 7): one, kept until death
	void OnPossess(APawn* InPawn) override;
	virtual void SetupInputComponent() override;
	void PlayerTick(float DeltaTime) override;
	// Every key, button and stick reaches the controller here first: the last one pressed says which device is in use
	virtual bool InputKey(const FInputKeyEventArgs& Params) override;
	virtual bool InputTouch(const FTouchId TouchId, const ETouchType::Type Type, const FVector2D& TouchLocation, const float Force, const uint64 Timestamp) override;
	void EndPlay(const EEndPlayReason::Type Reason) override;
	void Jump();
	// The pawn while it takes input: null after death or the level-clear flag (both turn its combat component's control off)
	class AMyCharacter* GetControlledChar() const;
	void OnMove(const struct FInputActionValue& Value);
	void OnDash(const struct FInputActionValue& Value);
	void OnAbilityInput(EInput Slot, bool bPressed);
	void OnShowFPS();
};
