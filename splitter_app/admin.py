from django.contrib import admin
from . models import Document, DocumentSplit, SplitSession

# Register your models here.
admin.site.register(Document)
admin.site.register(DocumentSplit)
admin.site.register(SplitSession)