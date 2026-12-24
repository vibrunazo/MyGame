#include "InputTriggerDirectionalDoubleTap.h"
#include "MyPlayerController.h"
#include "EnhancedPlayerInput.h"
#include "Engine/World.h"

ETriggerState UInputTriggerDirectionalDoubleTap::UpdateState_Implementation(const UEnhancedPlayerInput* PlayerInput, FInputActionValue ModifiedValue, float DeltaTime)
{
	// The world's clock, not a sum of DeltaTime: with every key up the engine doesn't call this, so a sum would stand
	// still between the taps however far apart they are (#40)
	const UWorld* World = PlayerInput ? PlayerInput->GetWorld() : nullptr;
	if (!World) return ETriggerState::None;
	const double Now = World->GetRealTimeSeconds();
	const FVector2D Direction = ModifiedValue.Get<FVector2D>();
	if (Direction.Size() < TapDepth)
	{
		LastReleaseTime = Now;
		return ETriggerState::None;
	}
	// a tap starts when the input comes back after being released; holding a direction is not tapping
	const bool bNewTap = LastReleaseTime > LastTapTime;
	bool bDoubleTap = false;
	const AMyPlayerController* Controller = Cast<AMyPlayerController>(PlayerInput->GetOuter());
	const float TapWindow = Controller && Controller->IsUsingGamepad() ? StickTapWindow : KeyTapWindow;
	if (bNewTap && Now - LastTapTime < TapWindow)
	{
		const float Cos = FVector2D::DotProduct(Direction.GetSafeNormal(), LastTapDirection.GetSafeNormal());
		bDoubleTap = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Cos, -1.f, 1.f))) <= MaxAngle;
	}
	if (bNewTap)
	{
		LastTapDirection = Direction;
		LastTapTime = Now;
	}
	return bDoubleTap ? ETriggerState::Triggered : ETriggerState::None;
}
