from django.urls import path

from . import views

urlpatterns = [
    path('me', views.Me.as_view()),
    path('account', views.Account.as_view()),
    path('account/export', views.AccountExport.as_view()),
    path('skills', views.SkillList.as_view()),
    path('appliances', views.ApplianceList.as_view()),
    path('appliances/<int:appliance_id>', views.ApplianceDetail.as_view()),
    path('chefs', views.ChefList.as_view()),
    path('chefs/<int:chef_id>', views.ChefDetail.as_view()),
]
