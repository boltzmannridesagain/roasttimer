from django.contrib import admin

from .models import Appliance, Chef, Household, Skill

admin.site.register([Household, Skill, Appliance, Chef])
