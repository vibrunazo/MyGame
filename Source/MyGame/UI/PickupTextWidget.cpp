#include "PickupTextWidget.h"
#include "Components/TextBlock.h"

void UPickupTextWidget::SetTexts(const FText& Title, const FText& Text)
{
	ItemNameText->SetText(Title);
	DescriptionText->SetText(Text);
}
