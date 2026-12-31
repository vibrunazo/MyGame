#pragma once

#include "CoreMinimal.h"
#include "GameplayCueNotify_Actor.h"
#include "PunchLookCue.generated.h"

/**
 * An effect seen on a character's hands and in its punches (GC_FireHands): particles on both hands, the trail its punches
 * leave and the sound of the weak ones. It lends the punches theirs and takes them back when the effect goes (issue #9).
 */
UCLASS()
class MYGAME_API APunchLookCue : public AGameplayCueNotify_Actor
{
	GENERATED_BODY()

public:
	bool OnActive_Implementation(AActor* MyTarget, const FGameplayCueParameters& Parameters) override;
	bool OnRemove_Implementation(AActor* MyTarget, const FGameplayCueParameters& Parameters) override;

	UPROPERTY(EditDefaultsOnly, Category = "Punch look")
	TObjectPtr<class UNiagaraSystem> HandParticles;
	UPROPERTY(EditDefaultsOnly, Category = "Punch look")
	TArray<FName> HandBones = { TEXT("middle_01_r"), TEXT("middle_01_l") };
	UPROPERTY(EditDefaultsOnly, Category = "Punch look")
	TObjectPtr<class UNiagaraSystem> Slash;
	UPROPERTY(EditDefaultsOnly, Category = "Punch look")
	TObjectPtr<class USoundBase> Woosh;

private:
	UPROPERTY()
	TArray<TObjectPtr<class UNiagaraComponent>> Particles;
};
