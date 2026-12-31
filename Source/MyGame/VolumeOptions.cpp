#include "VolumeOptions.h"
#include "MyGameInstance.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundMix.h"

void UVolumeOptions::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	// each map, before its actors begin to play: before its music starts
	FWorldDelegates::OnWorldInitializedActors.AddUObject(this, &UVolumeOptions::OnWorldStarts);
}

void UVolumeOptions::Deinitialize()
{
	FWorldDelegates::OnWorldInitializedActors.RemoveAll(this);
	Super::Deinitialize();
}

void UVolumeOptions::SetVolume(EVolumeKind Volume, float Value)
{
	(Volume == EVolumeKind::Music ? Music : Effects) = FMath::Clamp(Value, 0.f, 1.f);
	Apply(GetWorld());
}

void UVolumeOptions::OnWorldStarts(const FActorsInitializedParams& Params)
{
	if (Params.World && Params.World->GetGameInstance() == GetGameInstance()) Apply(Params.World);
}

void UVolumeOptions::Apply(const UWorld* World) const
{
	const UMyGameInstance* Game = Cast<UMyGameInstance>(GetGameInstance());
	if (!World || !Game || !Game->VolumeMix) return;
	// squared, as an ear hears it: half way down the slider sounds about half as loud
	UGameplayStatics::SetSoundMixClassOverride(World, Game->VolumeMix, Game->MusicClass, Music * Music, 1.f, 0.f);
	UGameplayStatics::SetSoundMixClassOverride(World, Game->VolumeMix, Game->EffectsClass, Effects * Effects, 1.f, 0.f);
}
