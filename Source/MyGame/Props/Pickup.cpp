// Fill out your copyright notice in the Description page of Project Settings.


#include "Pickup.h"
#include "AssTestProbe.h"
#include "PickupMeshActor.h"
#include "ItemDataAsset.h"
#include "Components/StaticMeshComponent.h"
#include "Components/BoxComponent.h"
#include "../Abilities/IGetHit.h"
#include "../Abilities/MyCombatAttributes.h"
#include "../Abilities/LootComponent.h"
#include "../Player/MyCharacter.h"
#include "../UI/WidgetActor.h"

#include "AbilitySystemComponent.h"
#include "TimerManager.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
// #include "Components/TimelineComponent.h"

// Sets default values
APickup::APickup()
{
	// ticks only during a drop's hop
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	// RootComponent = RootComp;
	BoxCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	BoxCollision->SetupAttachment(RootComponent);
	BoxCollision->SetBoxExtent(FVector(50.f, 50.f, 50.f));
	// no physics: a pickup stays where it lands (see BeginPlay)
	BoxCollision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BoxCollision->SetSimulatePhysics(false);
	RootComponent = BoxCollision;
	RootComp = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComp->SetupAttachment(RootComponent);

	//Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	//Mesh->SetupAttachment(RootComp);
	//Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	//Mesh->SetCollisionResponseToAllChannels(ECollisionResponse::ECR_Ignore);
	//Mesh->SetVisibility(true);
	//Mesh->SetHiddenInGame(true);
	BoxTrigger = CreateDefaultSubobject<UBoxComponent>(TEXT("Trigger"));
	BoxTrigger->SetupAttachment(RootComponent);
	BoxTrigger->SetBoxExtent(FVector(50.f, 50.f, 50.f));
	BoxTrigger->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	OnActorBeginOverlap.AddDynamic(this, &APickup::OnPickupBeginOverlap);

	LootComponent = CreateDefaultSubobject<ULootComponent>(TEXT("Loot Component"));

}

void APickup::OnConstruction(const FTransform & Transform)
{
	Super::OnConstruction(Transform);
	ApplyItemData();
}

// Called when the game starts or when spawned
void APickup::BeginPlay()
{
	Super::BeginPlay();

	if (bUseRandomPool && LootComponent)
	{
		SetItemData(LootComponent->GetRandomItem());
	}

	// A pickup has no physics: it rests on the floor below where it was placed or dropped, and a dropped one hops
	// there (Tick). Simulated, a pickup was pushed by the characters around it (a book placed in the start room was
	// shoved half a metre in a fight) and came to rest a centimetre apart from one fresh world to the next.
	// (BP_Pickup's box still says it simulates: this overrides it.)
	BoxCollision->SetSimulatePhysics(false);
	BoxCollision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RestZ = FindRestZ();

	FTimerHandle Handle;
	GetWorldTimerManager().SetTimer(Handle, this, &APickup::OnDelayedSpawn, FMath::RandRange(DelayedSpawnMin, DelayedSpawnMax), false);
	// bNetStartup is true when the actor was placed in the editor, false when spawned at runtime
	if (!bNetStartup)
	{
		AddActorLocalOffset(FVector(0.f, 0.f, 50.f));
		FVector NewScale = FVector(0.01f, 0.01f, 0.01f);
		RootComp->SetRelativeScale3D(NewScale);
	}
	else
	{
		SetActorLocation(FVector(GetActorLocation().X, GetActorLocation().Y, RestZ));
	}
}

float APickup::FindRestZ() const
{
	// the floor below: the first static geometry under the box's top, the box's bottom on it
	const FVector Here = GetActorLocation();
	const float HalfHeight = BoxCollision->GetScaledBoxExtent().Z;
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PickupRest), false, this);
	if (GetWorld()->LineTraceSingleByObjectType(Hit, Here + FVector(0.f, 0.f, HalfHeight), Here - FVector(0.f, 0.f, 10000.f),
		FCollisionObjectQueryParams(ECC_WorldStatic), Params))
	{
		return Hit.ImpactPoint.Z + HalfHeight;
	}
	return Here.Z;
}

void APickup::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// the hop: up at HopSpeed from where it appeared, down under the world's gravity onto RestZ
	HopTime += DeltaSeconds;
	const float Gravity = GetWorld()->GetGravityZ();
	float Z = HopStartZ + HopSpeed * HopTime + 0.5f * Gravity * HopTime * HopTime;
	const bool bLanded = HopSpeed + Gravity * HopTime < 0.f && Z <= RestZ;
	if (bLanded)
	{
		Z = RestZ;
		SetActorTickEnabled(false);
	}
	SetActorLocation(FVector(GetActorLocation().X, GetActorLocation().Y, Z));
}

void APickup::OnPickupBeginOverlap(AActor* OverlappingActor, AActor* OtherActor)
{

	// UE_LOG(LogTemp, Warning, TEXT("%s Overlapped %s"), *OverlappingActor->GetName(), *OtherActor->GetName());
	AMyCharacter* Char = Cast<AMyCharacter>(OtherActor);
	if (!Char || Char->GetTeam() != TeamWhoCanPickup) return;
	if (!bMaxHPCanPickup)
	{
		float hp = Char->GetAttributes()->GetHealth();
		float maxhp = Char->GetAttributes()->GetMaxHealth();
		if (hp >= maxhp) return;
	}
	if (ItemData)
	{
		Char->AddItemToInventory(ItemData);
		// The UI Widget that shows in the world letting player know he picked up this item
		if (UClass* WidgetClass = WidgetActorClass)
		{
			FVector Loc = GetActorLocation();
			FActorSpawnParameters params;
			params.Owner = this;
			AWidgetActor* NewWidget = GetWorld()->SpawnActor<AWidgetActor>(WidgetClass, Loc, FRotator::ZeroRotator, params);
			if (NewWidget)
			{
				NewWidget->SetWidgetText(ItemData);
			}
		}
	}
	if (PickupSound) ASS_TEST_PROBE(this, "sound", nullptr, PickupSound->GetPathName());
	if (PickupParticles) ASS_TEST_PROBE(this, "particles", nullptr, PickupParticles->GetPathName());
	if (PickupSound) UGameplayStatics::PlaySoundAtLocation(GetWorld(), PickupSound, GetActorLocation());
	if (PickupParticles) UNiagaraFunctionLibrary::SpawnSystemAttached(PickupParticles, OtherActor->GetRootComponent(), NAME_None, FVector(0.f, 0.f, -80.f), OtherActor->GetActorRotation(), EAttachLocation::SnapToTarget, true);
	// if (PickupParticles) UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), PickupParticles, GetActorLocation(), FRotator::ZeroRotator, FVector(1.f, 1.f, 1.f), true, true, ENCPoolMethod::None);
	Destroy();
}

void APickup::OnDelayedSpawn()
{
	// if I have an owner it means I was dropped by an enemy instead of by being placed in the map in the editor
	//if (GetOwner())
	// bNetStartup is true when the actor was placed in the editor, false when spawned at runtime
	if (!bNetStartup)
	{
		HopStartZ = GetActorLocation().Z;
		HopTime = 0.f;
		SetActorTickEnabled(true);
		FVector SpawnLoc = FVector(GetActorLocation());
		SpawnLoc.Z -= 20.f;
		if (SpawnParticles) ASS_TEST_PROBE(this, "particles", nullptr, SpawnParticles->GetPathName());
		if (SpawnSound) ASS_TEST_PROBE(this, "sound", nullptr, SpawnSound->GetPathName());
		if (SpawnParticles) UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), SpawnParticles, SpawnLoc, FRotator::ZeroRotator, FVector(1.f, 1.f, 1.f), true, true, ENCPoolMethod::None);
		if (SpawnSound) UGameplayStatics::PlaySoundAtLocation(GetWorld(), SpawnSound, GetActorLocation());

		if (CurveScale)
		{
			FOnTimelineFloat TimelineCallback;
			FOnTimelineEventStatic TimelineFinishedCallback;
			TimelineCallback.BindUFunction(this, FName("OnTimelineCallback"));
			MyTimeline.AddInterpFloat(CurveScale, TimelineCallback);
			MyTimeline.PlayFromStart();
			MyTimeline.TickTimeline(0.02f);
			GetWorldTimerManager().SetTimer(TimelineTimer, this, &APickup::OnTimelineUpdate, 0.02f, true);
		}
		auto ChildMesh = GetPickupMeshActor();
		if (ChildMesh) ChildMesh->SetMeshOutline();
	}
	if (GetPickupMeshActor()) GetPickupMeshActor()->Mesh->SetHiddenInGame(false);
	//Mesh->SetHiddenInGame(false);
	FTimerHandle Handle2;
	GetWorldTimerManager().SetTimer(Handle2, this, &APickup::EnablePickup, PickupTime, false);

}

void APickup::OnTimelineCallback()
{
	MyTimeline.GetTimelineLength();
	float Cur = CurveScale->GetFloatValue(MyTimeline.GetPlaybackPosition());
	FVector NewScale = FVector(Cur, Cur, Cur);
	RootComp->SetRelativeScale3D(NewScale);
	//UE_LOG(LogTemp, Warning, TEXT("timeline callback %f"), Cur);
}
void APickup::OnTimelineUpdate()
{
	MyTimeline.TickTimeline(0.02f);

	// UE_LOG(LogTemp, Warning, TEXT("timeline update, %f"), MyTimeline.GetPlaybackPosition());
	if (MyTimeline.GetPlaybackPosition() >= MyTimeline.GetTimelineLength())
	{
		// UE_LOG(LogTemp, Warning, TEXT("stopping timeline"));
		GetWorldTimerManager().ClearTimer(TimelineTimer);
	}
}

void APickup::EnablePickup()
{
	//UE_LOG(LogTemp, Warning, TEXT("enabling pickup"));
	BoxTrigger->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	// Mesh->SetVisibility(true);
}

void APickup::ApplyItemData()
{
	if (!ItemData) return;
	UpdateFromItemData(ItemData);

}

void APickup::UpdateFromItemData(UItemDataAsset* NewItemData)
{
	if (NewItemData->PickupMeshActorClass)
	{
		MeshActorClass = NewItemData->PickupMeshActorClass;
		BP_UpdateChildActor(NewItemData->PickupMeshActorClass);
	}
	else UE_LOG(LogTemp, Warning, TEXT("no PickupMeshActorClass"));
	if (NewItemData->PickupMesh)
	{
		if (GetPickupMeshActor())
		{
			GetPickupMeshActor()->Mesh->SetStaticMesh(NewItemData->PickupMesh);
		}
	}
	if (NewItemData->SpawnParticles) SpawnParticles = NewItemData->SpawnParticles;
	if (NewItemData->SpawnSound) SpawnSound = NewItemData->SpawnSound;
	if (NewItemData->PickupSound) PickupSound = NewItemData->PickupSound;
	if (NewItemData->PickupParticles) PickupParticles = NewItemData->PickupParticles;
	bMaxHPCanPickup = NewItemData->bMaxHPCanPickup;
}

void APickup::SetItemData(UItemDataAsset* NewItemData)
{
	if (!NewItemData) return;
	ItemData = NewItemData;
	ApplyItemData();
}

APickupMeshActor* APickup::GetPickupMeshActor()
{
	//if (APickupMeshActorRef) return APickupMeshActorRef; 
	APickupMeshActorRef = BP_GetChildActorRef();
	if (APickupMeshActorRef) return APickupMeshActorRef;
	return nullptr;
}
