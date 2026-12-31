#include "OptionsMenu.h"
#include "../VolumeOptions.h"
#include "../Level/RunSubsystem.h"
#include "../Level/FloorBuilder.h"
#include "Components/AudioComponent.h"
#include "Components/Button.h"
#include "Components/ProgressBar.h"
#include "Components/Slider.h"
#include "Components/TextBlock.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"

void UOptionsMenu::NativeConstruct()
{
	Super::NativeConstruct();
	const UVolumeOptions* Volumes = GetGameInstance()->GetSubsystem<UVolumeOptions>();
	MusicSlider->SetValue(Volumes->GetVolume(EVolumeKind::Music));
	EffectsSlider->SetValue(Volumes->GetVolume(EVolumeKind::Effects));
	MusicSlider->OnValueChanged.AddUniqueDynamic(this, &UOptionsMenu::OnMusicChanged);
	EffectsSlider->OnValueChanged.AddUniqueDynamic(this, &UOptionsMenu::OnEffectsChanged);
	EffectsSlider->OnMouseCaptureEnd.AddUniqueDynamic(this, &UOptionsMenu::PlayEffectsSample);
	BackButton->OnClicked.AddUniqueDynamic(this, &UOptionsMenu::OnBack);
	ShowVolumes();
	FocusNextFrame(MusicSlider);
}

void UOptionsMenu::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	MusicLabel->SetColorAndOpacity(MusicSlider->HasAnyUserFocus() ? FocusedLabelColor : LabelColor);
	EffectsLabel->SetColorAndOpacity(EffectsSlider->HasAnyUserFocus() ? FocusedLabelColor : LabelColor);
}

FReply UOptionsMenu::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();
	if (Key != EKeys::Escape && Key != EKeys::Gamepad_FaceButton_Right && Key != EKeys::Gamepad_Special_Right && Key != EKeys::Android_Back)
	{
		return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
	}
	Close();
	return FReply::Handled();
}

void UOptionsMenu::Close()
{
	if (!IsInViewport()) return;
	GetGameInstance()->GetSubsystem<UVolumeOptions>()->SaveConfig();
	if (MusicSampleRef) MusicSampleRef->FadeOut(0.3f, 0.f);
	MusicSampleRef = nullptr;
	RemoveFromParent();
	OnClosed.Broadcast();
}

void UOptionsMenu::OnMusicChanged(float Value)
{
	GetGameInstance()->GetSubsystem<UVolumeOptions>()->SetVolume(EVolumeKind::Music, Value);
	if (MusicSample && !MusicSampleRef && !URunSubsystem::GetFloorBuilder(this)) MusicSampleRef = UGameplayStatics::SpawnSound2D(this, MusicSample);
	ShowVolumes();
}

void UOptionsMenu::OnEffectsChanged(float Value)
{
	GetGameInstance()->GetSubsystem<UVolumeOptions>()->SetVolume(EVolumeKind::Effects, Value);
	// a drag plays it once, where it ends
	if (!EffectsSlider->HasMouseCapture()) PlayEffectsSample();
	ShowVolumes();
}

void UOptionsMenu::PlayEffectsSample()
{
	if (EffectsSample) UGameplayStatics::PlaySound2D(this, EffectsSample);
}

void UOptionsMenu::ShowVolumes()
{
	MusicFill->SetPercent(MusicSlider->GetValue());
	EffectsFill->SetPercent(EffectsSlider->GetValue());
	MusicText->SetText(FText::AsPercent(MusicSlider->GetValue()));
	EffectsText->SetText(FText::AsPercent(EffectsSlider->GetValue()));
}
