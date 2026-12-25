// The touch controls, for a phone: a stick under the left thumb, wherever it lands, and round buttons under the right.
// The buttons are the ones of the HUD's action bar the player's moves are on, with their icons, so a move learned from a
// book gets its button; jump and dash share one, which does what the moment calls for; a super move has a button of its own, with no modifier to hold. Shown while touch is the device
// in use (AMyPlayerController::ShowTouchControls), in the action bar's place.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "../MyBlueprintFunctionLibrary.h"
#include "TouchControlsWidget.generated.h"

// Where a button is. Distances are in 1080ths of the screen's height
USTRUCT(BlueprintType)
struct FTouchButton
{
	GENERATED_BODY()

	// The slot of the action bar it presses; None is the pause button
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Touch")
	EInput Slot = EInput::None;

	// From the screen's bottom right corner to the button's center, left and up
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Touch")
	FVector2D Offset = FVector2D::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Touch")
	float Diameter = 150.f;

	// How far past the button's edge a touch still means it. Where several reach, the one with the nearest edge gets it
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Touch")
	float Reach = 150.f;
};

UCLASS()
class MYGAME_API UTouchControlsWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	UTouchControlsWidget(const FObjectInitializer& ObjectInitializer);

	// Lets go of the stick and of every button: before the controls are hidden, as a finger still down goes unnoticed then
	void ReleaseAll();
	// Input's move can't be used for Duration seconds: its button fills up again meanwhile
	void ShowCooldown(EInput Input, float Duration);
	// Where a button is on the screen, in the desktop's pixels; zero if the controls or the button don't show
	FVector2D GetButtonPosition(EInput Input) const;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Touch")
	TArray<FTouchButton> Buttons;

	// The pause button: from the screen's top right corner to its center, left and down, and its diameter
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Touch")
	FTouchButton PauseButton;

	// How far the thumb goes from where it landed for a full push; farther, the stick follows it
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Touch")
	float StickRadius = 130.f;

	// The part of the way that does nothing, and the part where the push is already full
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Touch")
	FVector2D StickRange = FVector2D(0.2, 0.7);

	// The part of the screen's width, from the left, where a thumb takes the stick
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Touch")
	float StickZone = 0.45f;

protected:
	virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect, FSlateWindowElementList& Out,
		int32 LayerId, const FWidgetStyle& Style, bool bParentEnabled) const override;
	virtual FReply NativeOnTouchStarted(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual FReply NativeOnTouchMoved(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual FReply NativeOnTouchEnded(const FGeometry& Geometry, const FPointerEvent& Event) override;

private:
	// A finger on a button
	struct FHeldButton
	{
		EInput Slot = EInput::None;
		int32 Finger = 0;
		uint64 PressFrame = 0;
		bool bLetGo = false;
	};

	class AMyPlayerController* GetController() const;
	// The action bar's button for Input if it shows: the player has a move there
	class UActionButtonWidget* FindShownButton(EInput Input) const;
	static double GetUnit(const FVector2D& Size) { return Size.Y / 1080.0; }
	FVector2D GetCenter(const FTouchButton& Button, const FVector2D& Size) const;
	// How far past the button's edge Position is, in 1080ths of the screen's height; negative on it
	double GetMiss(const FTouchButton& Button, const FVector2D& Position, const FVector2D& Size) const;
	void MoveStick(const FVector2D& Position, double Unit);
	void LetGo(EInput Input);

	TArray<FHeldButton> Held;
	TMap<EInput, FVector2D> Cooldowns;  // when each started and ends, in the world's seconds
	int32 StickFinger = INDEX_NONE;
	FVector2D StickCenter = FVector2D::ZeroVector;
	FVector2D StickThumb = FVector2D::ZeroVector;
	FVector2D StickValue = FVector2D::ZeroVector;  // X forward, Y right, as IA_Move

	bool bJumps = false;  // what the jump's button would do now, else a dash

	FSlateBrush Disc;
	FSlateBrush Ring;
};
