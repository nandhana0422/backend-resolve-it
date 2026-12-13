from django.urls import path

from . import views

urlpatterns = [
    path("categories/", views.CategoryListView.as_view()),
    path("complaints/", views.ComplaintListCreateView.as_view()),
    path("complaints/<int:pk>/", views.ComplaintDetailView.as_view()),
    path("complaints/<int:pk>/status/", views.ComplaintStatusView.as_view()),
    path("complaints/<int:pk>/attachment/", views.AttachmentView.as_view()),
]
