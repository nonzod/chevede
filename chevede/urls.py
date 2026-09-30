from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from chevede.core.chat_views import conversation, conversations
from chevede.core.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("", conversations, name="chat"),
    path("chat/<uuid:conversation_id>/", conversation, name="conversation"),
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(next_page="login"), name="logout"),
]
