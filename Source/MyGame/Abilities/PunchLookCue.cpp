#include "PunchLookCue.h"
#include "../Player/MyCharacter.h"
#include "Components/SkeletalMeshComponent.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"

bool APunchLookCue::OnActive_Implementation(AActor* MyTarget, const FGameplayCueParameters& /*Parameters*/)
{
	AMyCharacter* Char = Cast<AMyCharacter>(MyTarget);
	if (!Char) return false;
	for (const FName& Bone : HandBones)
	{
		if (HandParticles) Particles.Add(UNiagaraFunctionLibrary::SpawnSystemAttached(HandParticles, Char->GetMesh(), Bone,
			FVector::ZeroVector, FRotator::ZeroRotator, EAttachLocation::SnapToTarget, true));
	}
	Char->LendPunchLook(this, Slash, Woosh);
	return true;
}

bool APunchLookCue::OnRemove_Implementation(AActor* MyTarget, const FGameplayCueParameters& /*Parameters*/)
{
	for (UNiagaraComponent* Hand : Particles)
	{
		if (IsValid(Hand)) Hand->Deactivate();
	}
	Particles.Reset();
	if (AMyCharacter* Char = Cast<AMyCharacter>(MyTarget)) Char->TakeBackPunchLook(this);
	return true;
}
