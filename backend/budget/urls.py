from django.urls import path

from . import views

urlpatterns = [
    path("bootstrap/", views.bootstrap),
    path("auth/register/", views.register),
    path("auth/login/", views.sign_in),
    path("auth/logout/", views.sign_out),
    path("auth/me/", views.me),
    path("profile/", views.profile),
    path("categories/", views.categories),
    path("categories/<int:pk>/", views.category_detail),
    path("transactions/", views.transactions),
    path("transactions/<int:pk>/reverse/", views.reverse_transaction),
    path("summary/", views.summary),
    path("budget/", views.budget_limit),
]
