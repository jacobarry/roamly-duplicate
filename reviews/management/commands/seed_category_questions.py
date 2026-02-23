from django.core.management.base import BaseCommand
from reviews.models import Category, CategoryQuestion

class Command(BaseCommand):
    help = 'Seeds default questions for each category'

    def handle(self, *args, **kwargs):
        question_data = {
            "hotels": [
                "Hotel/Resort Name?",
                "Was the staff helpful and friendly?",
                "Would you recommend this hotel to others?"
            ],
            "restaurant": [
                "How was the food quality?",
                "Was the service prompt and courteous?",
                "Would you dine here again?"
            ],
            "tours": [
                "Was the tour guide knowledgeable?",
                "Did the tour follow the promised itinerary?",
                "Was the experience worth the cost?"
            ],
            "cruise": [
                "How was the onboard experience?",
                "Were the amenities and activities enjoyable?",
                "Would you go on this cruise line again?"
            ]
        }

        for slug, questions in question_data.items():
            try:
                category = Category.objects.get(slug=slug)
                for q in questions:
                    CategoryQuestion.objects.get_or_create(category=category, question_text=q)
                self.stdout.write(self.style.SUCCESS(f"✅ Added questions to {category.name}"))
            except Category.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"❌ Category with slug '{slug}' not found."))
