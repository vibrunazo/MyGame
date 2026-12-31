#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Engine/World.h"
#include "VolumeOptions.generated.h"

UENUM(BlueprintType)
enum class EVolume : uint8
{
	Music,
	// Every sound that isn't music: the project's default sound class
	Effects
};

/**
 * The player's volumes, 0 to 1, kept in the user's own GameUserSettings.ini. Each is a sound class's volume in the sound mix
 * that always plays (the project's default base mix); the game instance's Blueprint names the three (UMyGameInstance).
 */
UCLASS(config = GameUserSettings)
class MYGAME_API UVolumeOptions : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	void Initialize(FSubsystemCollectionBase& Collection) override;
	void Deinitialize() override;

	UFUNCTION(BlueprintPure, Category = "Volume")
	float GetVolume(EVolume Volume) const { return Volume == EVolume::Music ? Music : Effects; }
	/** Heard at once; kept once SaveConfig is called. */
	UFUNCTION(BlueprintCallable, Category = "Volume")
	void SetVolume(EVolume Volume, float Value);

private:
	void OnWorldStarts(const FActorsInitializedParams& Params);
	void Apply(const UWorld* World) const;

	UPROPERTY(config)
	float Music = 1.f;
	UPROPERTY(config)
	float Effects = 1.f;
};
