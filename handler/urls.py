from django.urls import path
from . import views
from . import chapter_views  # This import is critical

app_name = "handler"

urlpatterns = [
    # Your existing working URLs
    path('', views.UploadDocumentView.as_view(), name='upload_document'),
    path('documents/', views.DocumentListView.as_view(), name='document_list'),
    path('batch/<uuid:batch_id>/status/', views.BatchStatusView.as_view(), name='batch_status'),
    path('document/<int:document_id>/chapters/', views.ChapterListView.as_view(), name='chapter_list'),
    
    # Chapter processing URLs - make sure these are exactly here
    path('chapter/<int:chapter_id>/process/', chapter_views.ProcessChapterView.as_view(), name='process_chapter'),
    path('chapters/batch-process/', chapter_views.BatchProcessChaptersView.as_view(), name='batch_process_chapters'),
    path('chapter/<int:chapter_id>/history/', chapter_views.ChapterProcessHistoryView.as_view(), name='chapter_history'),
    path('chapter/<int:chapter_id>/mark-ready/', chapter_views.MarkChapterReadyView.as_view(), name='mark_chapter_ready'),
    path('chapter/<int:chapter_id>/revert/', chapter_views.RevertChapterView.as_view(), name='revert_chapter'),
    
    # Debug URL
    path('chapter-debug/', chapter_views.DebugChapterView.as_view(), name='chapter_debug'),

    path('chapter/<int:handler_chapter_id>/import/', chapter_views.import_chapter_to_lesson, name='import_chapter'),
    path('ajax/get-unites/', views.get_unites_by_level, name='ajax_get_unites'),
    path('ajax/get-chapters/', views.get_chapters_by_unite, name='ajax_get_chapters'),

    path('levels/', views.LevelListView.as_view(), name='level_list'),
    path('levels/<str:level>/unites/', views.UniteListView.as_view(), name='unite_list'),
    path('levels/<str:level>/unites/<str:unite>/documents/', views.DocumentListByUniteView.as_view(), name='document_list_by_unite'),
]