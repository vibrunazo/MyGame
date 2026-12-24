// Fires once when a 2D input is tapped twice in (about) the same direction: the dash.

#pragma once

#include "CoreMinimal.h"
#include "InputTriggers.h"
#include "InputTriggerDirectionalDoubleTap.generated.h"

UCLASS(NotBlueprintable, meta = (DisplayName = "Directional Double Tap"))
class MYGAME_API UInputTriggerDirectionalDoubleTap : public UInputTrigger
{
	GENERATED_BODY()

public:
	// Most seconds between the starts of the two taps, on keys
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trigger Settings")
	float KeyTapWindow = 0.3f;

	// The same on a gamepad: a stick takes longer to flick twice
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trigger Settings")
	float StickTapWindow = 0.45f;

	// How far the stick must go (0..1) to count as a tap; keys always reach 1
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trigger Settings")
	float TapDepth = 0.6f;

	// Most degrees between the two taps' directions
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Trigger Settings")
	float MaxAngle = 20.f;

protected:
	virtual ETriggerType GetTriggerType_Implementation() const override { return ETriggerType::Explicit; }
	virtual ETriggerState UpdateState_Implementation(const UEnhancedPlayerInput* PlayerInput, FInputActionValue ModifiedValue, float DeltaTime) override;

private:
	double LastTapTime = -990.0;
	// after the last tap, so the very first press counts as one
	double LastReleaseTime = -989.0;
	FVector2D LastTapDirection = FVector2D::ZeroVector;
};
