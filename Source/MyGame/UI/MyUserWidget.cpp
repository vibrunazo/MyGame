// Fill out your copyright notice in the Description page of Project Settings.


#include "MyUserWidget.h"
#include "../MyGameInstance.h"
#include "../Player/MyCharacter.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Widgets/Input/SVirtualJoystick.h"
#include "Containers/Ticker.h"

UMyGameInstance* UMyUserWidget::GetMyGameInstance()
{
    UGameInstance* GI = GetGameInstance();
    UMyGameInstance* MyGI = Cast<UMyGameInstance>(GI);
    return MyGI;
}

TArray<UItemDataAsset*> UMyUserWidget::GetInventory()
{
    UGameInstance* GI = GetGameInstance();
    UMyGameInstance* MyGI = Cast<UMyGameInstance>(GI);
    if (MyGI)
    {
        return MyGI->Inventory;
    }
    return {};
}

float UMyUserWidget::GetMaxHealthAttr()
{
    UGameInstance* GI = GetGameInstance();
    UMyGameInstance* MyGI = Cast<UMyGameInstance>(GI);
    if (MyGI && MyGI->PlayerCharRef && MyGI->PlayerCharRef->GetAttributes())
    {
         return MyGI->PlayerCharRef->GetAttributes()->GetMaxHealth();
    }
    return 0.0f;
}
float UMyUserWidget::GetAttackAttr()
{
    UGameInstance* GI = GetGameInstance();
    UMyGameInstance* MyGI = Cast<UMyGameInstance>(GI);
    if (MyGI && MyGI->PlayerCharRef && MyGI->PlayerCharRef->GetAttributes())
    {
         return MyGI->PlayerCharRef->GetAttributes()->GetPhysicalDamage();
    }
    return 0.0f;
}
float UMyUserWidget::GetDefenseAttr()
{
    UGameInstance* GI = GetGameInstance();
    UMyGameInstance* MyGI = Cast<UMyGameInstance>(GI);
    if (MyGI && MyGI->PlayerCharRef && MyGI->PlayerCharRef->GetAttributes())
    {
         return MyGI->PlayerCharRef->GetAttributes()->GetDefense();
    }
    return 0.0f;
}
float UMyUserWidget::GetSpeedAttr()
{
    UGameInstance* GI = GetGameInstance();
    UMyGameInstance* MyGI = Cast<UMyGameInstance>(GI);
    if (MyGI && MyGI->PlayerCharRef && MyGI->PlayerCharRef->GetAttributes())
    {
        return MyGI->PlayerCharRef->GetSpeedMultiplier();
    }
    return 0.0f;
}
float UMyUserWidget::GetAttackSpeedAttr()
{
    UGameInstance* GI = GetGameInstance();
    UMyGameInstance* MyGI = Cast<UMyGameInstance>(GI);
    if (MyGI && MyGI->PlayerCharRef && MyGI->PlayerCharRef->GetAttributes())
    {
        return MyGI->PlayerCharRef->GetAttributes()->GetAttackSpeed();
    }
    return 0.0f;
}

void UMyUserWidget::NativeConstruct()
{
    Super::NativeConstruct();
    if (!WidgetTree || !SVirtualJoystick::ShouldDisplayTouchInterface()) return;
    WidgetTree->ForEachWidget([](UWidget* Widget)
    {
        UButton* Button = Cast<UButton>(Widget);
        UButtonSlot* Content = Button && Button->GetChildrenCount() ? Cast<UButtonSlot>(Button->GetChildAt(0)->Slot) : nullptr;
        if (Content) Content->SetPadding(FMargin(40.f, 24.f));
    });
}

void UMyUserWidget::FocusNextFrame(UWidget* Widget)
{
    // a widget only takes focus once it's in the viewport's hierarchy
    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(Widget, [this, Widget](float)
    {
        if (APlayerController* PC = GetOwningPlayer()) Widget->SetUserFocus(PC);
        else Widget->SetKeyboardFocus();
        return false;  // once
    }));
}

void UMyUserWidget::FocusFirstButton()
{
    // next frame: whether a button is visible is only known once it's in the viewport's hierarchy
    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float)
    {
        UButton* First = nullptr;
        if (WidgetTree)
        {
            WidgetTree->ForEachWidget([&First](UWidget* Widget)
            {
                UButton* Button = Cast<UButton>(Widget);
                if (!First && Button && Button->GetIsEnabled() && Button->IsVisible() && Button->GetIsFocusable()) First = Button;
            });
        }
        if (First)
        {
            if (APlayerController* PC = GetOwningPlayer()) First->SetUserFocus(PC);
            else First->SetKeyboardFocus();
        }
        return false;
    }));
}
