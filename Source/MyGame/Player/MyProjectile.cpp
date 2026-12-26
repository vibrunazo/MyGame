// Fill out your copyright notice in the Description page of Project Settings.


#include "MyProjectile.h"
#include "AssCombatLibrary.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "TimerManager.h"

// Sets default values
AMyProjectile::AMyProjectile()
{
 	// Set this pawn to call Tick() every frame.  You can turn this off to improve performance if you don't need it.
	PrimaryActorTick.bCanEverTick = true;

	// The movement sweeps it against the level's static geometry and nothing else, so the shot stops at a wall. It is no
	// WorldStatic itself, or the enemies' sight and every search for a floor would take a shot for a wall
	Core = CreateDefaultSubobject<USphereComponent>(TEXT("Core"));
	RootComponent = Core;
	// as thin as the line of sight: who sees his target past a corner by a hair doesn't shoot the corner
	Core->InitSphereRadius(0.1f);
	Core->SetCollisionObjectType(ECollisionChannel::ECC_WorldDynamic);
	Core->SetCollisionResponseToAllChannels(ECollisionResponse::ECR_Ignore);
	Core->SetCollisionResponseToChannel(ECollisionChannel::ECC_WorldStatic, ECollisionResponse::ECR_Block);
	Core->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Core->SetGenerateOverlapEvents(false);
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Core);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCollisionObjectType(ECollisionChannel::ECC_WorldDynamic);
	Mesh->SetGenerateOverlapEvents(false);
	MovementComp = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("Projectile Movement"));
	MovementComp->InitialSpeed = 800.0f;
	MovementComp->ProjectileGravityScale = 0.0f;
	InitialLifeSpan = 2.0f;


}

// Called when the game starts or when spawned
void AMyProjectile::BeginPlay()
{
	Super::BeginPlay();

	MovementComp->OnProjectileStop.AddDynamic(this, &AMyProjectile::OnBlocked);
}

void AMyProjectile::OnBlocked(const FHitResult& Wall)
{
	// on the next tick: its hit box goes over the last stretch, up to the wall, after this move
	GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]() { UAssCombatLibrary::BurstProjectile(this); }));
}

// Called every frame
void AMyProjectile::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

}

// Called to bind functionality to input
void AMyProjectile::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

}

