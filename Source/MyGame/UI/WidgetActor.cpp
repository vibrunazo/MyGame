// Fill out your copyright notice in the Description page of Project Settings.


#include "WidgetActor.h"
#include "Components/WidgetComponent.h"
#include "PickupTextWidget.h"
#include "Components/SceneComponent.h"

// Sets default values
AWidgetActor::AWidgetActor()
{
 	// Set this actor to call Tick() every frame.  You can turn this off to improve performance if you don't need it.
	PrimaryActorTick.bCanEverTick = false;

	MyRoot = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = MyRoot;
	WidgetComp = CreateDefaultSubobject<UWidgetComponent>(TEXT("PickupWidget"));
	WidgetComp->SetupAttachment(RootComponent);
	WidgetComp->SetRelativeLocation(FVector(0.0f, 0.0f, -90.0f));
	WidgetComp->SetWidgetSpace(EWidgetSpace::Screen);

}

// Called when the game starts or when spawned
void AWidgetActor::BeginPlay()
{
	Super::BeginPlay();


	
}

void AWidgetActor::Show(AActor* Owner, TSubclassOf<AWidgetActor> Class, const FVector& Where, const FText& Title, const FText& Text)
{
	if (!Class) return;
	FActorSpawnParameters Params;
	Params.Owner = Owner;
	AWidgetActor* Shown = Owner->GetWorld()->SpawnActor<AWidgetActor>(Class, Where, FRotator::ZeroRotator, Params);
	if (!Shown) return;
	// its widget fades out after 2.5 s
	Shown->SetLifeSpan(5.f);
	if (UPickupTextWidget* Widget = Cast<UPickupTextWidget>(Shown->WidgetComp->GetUserWidgetObject())) Widget->SetTexts(Title, Text);
}
