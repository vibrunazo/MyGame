// Fill out your copyright notice in the Description page of Project Settings.


#include "Door.h"
#include "../UI/WidgetActor.h"

#include "Components/StaticMeshComponent.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "GameFramework/Pawn.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"

// Sets default values
ADoor::ADoor()
{
 	// Set this actor to call Tick() every frame.  You can turn this off to improve performance if you don't need it.
	// PrimaryActorTick.bCanEverTick = true;

	MyRoot = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = MyRoot;
	BoxCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	BoxCollision->SetupAttachment(RootComponent);
	BoxCollision->SetBoxExtent(FVector(20.0f, 100.0f, 100.0f));
	BoxCollision->SetRelativeLocation(FVector(0.f, 0.f, 100.f));
	BoxCollision->SetCollisionResponseToChannel(ECollisionChannel::ECC_Pawn, ECollisionResponse::ECR_Block);
	// shut, it stops shots too (AMyProjectile's core)
	BoxCollision->SetCollisionResponseToChannel(ECollisionChannel::ECC_WorldDynamic, ECollisionResponse::ECR_Block);
	BoxCollision->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	BoxCollision->SetCollisionObjectType(ECollisionChannel::ECC_WorldStatic);
	DoorMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Door Mesh"));
	DoorMesh->SetupAttachment(RootComponent);
	DoorMesh->SetRelativeLocation(FVector(0.f, 0.f, 100.f));
	DoorMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DoorFrame = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Door Frame"));
	DoorFrame->SetupAttachment(RootComponent);
	DoorFrame->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	SymbolMeshA = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Symbol Mesh A"));
	SymbolMeshB = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Symbol Mesh B"));
	SymbolMeshA->SetupAttachment(DoorFrame);
	SymbolMeshB->SetupAttachment(DoorFrame);
	SymbolMeshA->SetRelativeLocation(FVector(0.f, 0.f, 300.f));
	SymbolMeshB->SetRelativeLocation(FVector(0.f, 0.f, 300.f));
	SymbolMeshB->SetRelativeRotation(FRotator(0.f, 180.f, 0.f));
	LightA = CreateDefaultSubobject<UPointLightComponent>(TEXT("Light A"));
	LightB = CreateDefaultSubobject<UPointLightComponent>(TEXT("Light B"));
	LightA->SetupAttachment(RootComponent);
	LightB->SetupAttachment(RootComponent);
	LightA->SetRelativeLocation(FVector(100.f, 0.f, 300.f));
	LightB->SetRelativeLocation(FVector(-100.f, 0.f, 300.f));
	LightA->SetLightColor(FLinearColor(0.8f, 0.8f, 0.3f));
	LightB->SetLightColor(FLinearColor(0.8f, 0.8f, 0.3f));
	LightA->CastShadows = false;
	LightB->CastShadows = false;
	LockMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Lock Mesh"));
	LockMesh->SetupAttachment(RootComponent);
	LockMesh->SetRelativeLocation(FVector(0.f, 0.f, 110.f));
	LockMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LockMesh->SetVisibility(false);
	LockedTrigger = CreateDefaultSubobject<UBoxComponent>(TEXT("Locked Trigger"));
	LockedTrigger->SetupAttachment(RootComponent);
	LockedTrigger->SetBoxExtent(FVector(110.f, 100.f, 100.f));
	LockedTrigger->SetRelativeLocation(FVector(0.f, 0.f, 100.f));
	LockedTrigger->SetCollisionResponseToAllChannels(ECollisionResponse::ECR_Ignore);
	LockedTrigger->SetCollisionResponseToChannel(ECollisionChannel::ECC_Pawn, ECollisionResponse::ECR_Overlap);
	LockedTrigger->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LockedTrigger->SetCanEverAffectNavigation(false);
	LockedTrigger->OnComponentBeginOverlap.AddDynamic(this, &ADoor::OnLockedTrigger);
}

// Called when the game starts or when spawned
void ADoor::BeginPlay()
{
	Super::BeginPlay();

	
}

// Called every frame
void ADoor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	SymbolMeshA->SetStaticMesh(nullptr);
	SymbolMeshB->SetStaticMesh(nullptr);
}

void ADoor::OpenDoor()
{
	bWantsOpen = true;
	Update();
}

void ADoor::CloseDoor()
{
	bWantsOpen = false;
	Update();
}

void ADoor::Lock()
{
	bIsLocked = true;
	Update();
}

void ADoor::Unlock()
{
	bIsLocked = false;
	Update();
}

void ADoor::Update()
{
	LockMesh->SetVisibility(bIsLocked);
	LockedTrigger->SetCollisionEnabled(bIsLocked ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	const bool bOpen = bWantsOpen && !bIsLocked;
	if (bOpen == bIsDoorOpen) return;
	bIsDoorOpen = bOpen;
	BoxCollision->SetCollisionEnabled(bOpen ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
	DoorMesh->AddLocalOffset(FVector(0.f, 0.f, bOpen ? 150.f : -150.f));
	if (bOpen) OnOpenDoorBP();
	else OnCloseDoorBP();
	UE_LOG(LogTemp, Warning, TEXT("%s Door"), bOpen ? TEXT("Opening") : TEXT("Closing"));
}

void ADoor::OnLockedTrigger(UPrimitiveComponent* Overlapped, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex, bool bFromSweep, const FHitResult& Sweep)
{
	const APawn* Pawn = Cast<APawn>(Other);
	// the text takes 3 s to come and go: one at a time
	if (!bIsLocked || !Pawn || !Pawn->IsPlayerControlled() || GetWorld()->GetTimeSeconds() - LastTextTime < 3.0) return;
	LastTextTime = GetWorld()->GetTimeSeconds();
	AWidgetActor::Show(this, LockedTextActor, Pawn->GetActorLocation(), LockedTitle, LockedText);
}

void ADoor::SetSymbol(ETileType SymbolType)
{
	FVector SpawnLoc = GetActorLocation();
	SpawnLoc.Z += 350.f;
	switch (SymbolType)
	{
	case ETileType::Treasure:
		SymbolMeshA->SetStaticMesh(TreasureMesh);
		SymbolMeshB->SetStaticMesh(TreasureMesh);
		if (TreasureParticles) UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), TreasureParticles, SpawnLoc, FRotator::ZeroRotator, FVector(1.f, 1.f, 1.f), true, true, ENCPoolMethod::None);
		LightA->SetLightColor(FLinearColor(0.9f, 0.9f, 0.1f));
		LightB->SetLightColor(FLinearColor(0.9f, 0.9f, 0.1f));
		break;
	
	case ETileType::Boss:
		SymbolMeshA->SetStaticMesh(BossMesh);
		SymbolMeshB->SetStaticMesh(BossMesh);
		if (BossParticles) UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), BossParticles, SpawnLoc, FRotator::ZeroRotator, FVector(1.f, 1.f, 1.f), true, true, ENCPoolMethod::None);
		LightA->SetLightColor(FLinearColor(0.9f, 0.1f, 0.1f));
		LightB->SetLightColor(FLinearColor(0.9f, 0.1f, 0.1f));
		break;
	
	default:
		break;
	}
}