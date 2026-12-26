// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "MyProjectile.generated.h"

UCLASS()
class MYGAME_API AMyProjectile : public APawn
{
	GENERATED_BODY()

public:
	// Sets default values for this pawn's properties
	AMyProjectile();

	// What a wall stops: a small core, so a shot from the floor still clears a platform 1 m high and hits who stands on it
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Projectile)
	class USphereComponent* Core;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Projectile)
	class UStaticMeshComponent* Mesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = Projectile)
	class UProjectileMovementComponent* MovementComp;

protected:
	// Called when the game starts or when spawned
	virtual void BeginPlay() override;
	// A shot ends at the first wall, box or pillar in its way. Whom it hits is its hit box's business
	UFUNCTION()
	void OnBlocked(const FHitResult& Wall);

public:	
	// Called every frame
	virtual void Tick(float DeltaTime) override;

	// Called to bind functionality to input
	virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;

};
