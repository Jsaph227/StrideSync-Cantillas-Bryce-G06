from django.urls import path

from . import views

app_name = 'steps'

urlpatterns = [
    path('', views.step_list, name='list'),
    path('export/', views.step_export, name='export'),
    path('log/', views.step_create, name='create'),
    path('<int:pk>/edit/', views.step_update, name='update'),
    path('<int:pk>/delete/', views.step_delete, name='delete'),

    path('goals/', views.goals, name='goals'),
    path('goals/<str:period>/set/', views.goal_set, name='goal_set'),
    path('goals/<str:period>/delete/', views.goal_delete, name='goal_delete'),
]
