from django.contrib import admin
from . models import FeedbackType, Feedback, FeedbackAnalytics, FeedbackResponse

# Register your models here.
admin.site.register(FeedbackResponse)
admin.site.register(Feedback)
admin.site.register(FeedbackAnalytics)
admin.site.register(FeedbackType)