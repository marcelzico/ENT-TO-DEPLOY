from django.contrib import admin
from .models import DiaryEntry, ClinicalCase, ClinicalSkill, StructuredStudySession, ExternalStudySession

# Register your models here.
admin.site.register(DiaryEntry)
admin.site.register(StructuredStudySession)
admin.site.register(ExternalStudySession)
admin.site.register(ClinicalCase)
admin.site.register(ClinicalSkill)