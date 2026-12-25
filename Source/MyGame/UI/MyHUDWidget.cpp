// Fill out your copyright notice in the Description page of Project Settings.


#include "MyHUDWidget.h"

float UMyHUDWidget::GetHealth()
{
    return Health;
}

float UMyHUDWidget::GetMana()
{
    return Mana;
}

void UMyHUDWidget::ShowActionBar(bool bShow)
{
	if (UWidget* Bar = GetWidgetFromName(TEXT("WBP_ActionBar"))) Bar->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Hidden);
}
