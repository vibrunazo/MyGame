// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "MyCharacter.h"
#include "EnemyCharBase.generated.h"

/**
 * 
 */
UCLASS()
class MYGAME_API AEnemyCharBase : public AMyCharacter
{
	GENERATED_BODY()
public:
	AEnemyCharBase();
	void SetDefaultProperties() override;
	void BeginPlay() override;
	void Tick(float DeltaSeconds) override;

	void OnDamaged(AActor* SourceActor, float Damage, FGameplayEffectSpec Effect) override;

	void SetOutline();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy Base")
	float OutlineRemoveDelay = 3.5f;
	// Taking damage aggroes this enemy (and its room) on the attacker, as seeing them does: hit from beyond its sight,
	// it still turns to fight
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy Base")
	bool bAggroWhenHit = true;
	// Its own moves stop at the edge of the floor: while it attacks it can't leave the floor, so it never leaps into a pit.
	// It still steps off a ledge on foot, and a hit that breaks its attack still throws it off
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy Base")
	bool bMovesStopAtLedges = false;

protected:
	FTimerHandle OutlineTimer;
};
