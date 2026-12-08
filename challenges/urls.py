from django.urls import path

from . import views

app_name = 'challenges'

urlpatterns = [
    path('', views.challenge_list, name='list'),
    path('<int:pk>/', views.challenge_detail, name='detail'),
    path('<int:pk>/join/', views.challenge_join, name='join'),
    path('<int:pk>/leave/', views.challenge_leave, name='leave'),

    path('leaderboard/', views.leaderboard, name='leaderboard'),

    path('manage/', views.manage_list, name='manage_list'),
    path('manage/new/', views.manage_create, name='manage_create'),
    path('manage/<int:pk>/edit/', views.manage_update, name='manage_update'),
    path('manage/<int:pk>/delete/', views.manage_delete, name='manage_delete'),
]
