// Fill out your copyright notice in the Description page of Project Settings.


#include "MainMenu.h"
#include "OptionsMenu.h"
#include "../Player/MyPlayerController.h"
#include "Components/Button.h"

void UMainMenu::NativeConstruct()
{
	Super::NativeConstruct();
	if (ResumeButton) ResumeButton->OnClicked.AddUniqueDynamic(this, &UMainMenu::Resume);
	if (OptionsButton) OptionsButton->OnClicked.AddUniqueDynamic(this, &UMainMenu::OpenOptions);
	FocusFirstButton();
}

void UMainMenu::OpenOptions()
{
	if (!Options || OptionsRef) return;
	OptionsRef = CreateWidget<UOptionsMenu>(GetOwningPlayer(), Options);
	OptionsRef->OnClosed.AddUObject(this, &UMainMenu::OnOptionsClosed);
	OptionsRef->AddToViewport(1);
	SetVisibility(ESlateVisibility::Collapsed);
}

bool UMainMenu::CloseOptions()
{
	if (!OptionsRef) return false;
	OptionsRef->Close();
	return true;
}

void UMainMenu::OnOptionsClosed()
{
	OptionsRef = nullptr;
	SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	FocusNextFrame(OptionsButton);
}

void UMainMenu::Resume()
{
	AMyPlayerController* Controller = GetOwningPlayer<AMyPlayerController>();
	if (Controller && Controller->bIsPaused) Controller->OnPausePressed();
}
