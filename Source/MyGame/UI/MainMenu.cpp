// Fill out your copyright notice in the Description page of Project Settings.


#include "MainMenu.h"
#include "../Player/MyPlayerController.h"
#include "Components/Button.h"

void UMainMenu::NativeConstruct()
{
	Super::NativeConstruct();
	if (ResumeButton) ResumeButton->OnClicked.AddUniqueDynamic(this, &UMainMenu::Resume);
	FocusFirstButton();
}

void UMainMenu::Resume()
{
	AMyPlayerController* Controller = GetOwningPlayer<AMyPlayerController>();
	if (Controller && Controller->bIsPaused) Controller->OnPausePressed();
}
