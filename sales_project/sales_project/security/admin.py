from django.contrib import admin
from django.contrib.auth.models import User, Group, Permission

# NO registres User, Group o Permission porque Django ya los registra
# Solo registra modelos personalizados si los tuvieras

# Si quieres personalizar cómo se ven en el admin, puedes desregistrar y volver a registrar
# Pero para este proyecto, no es necesario

# Opcional: Desregistrar y volver a registrar con personalización
# admin.site.unregister(User)
# admin.site.unregister(Group)
# admin.site.unregister(Permission)

# Si quieres personalizar el admin de User, descomenta esto:
# class CustomUserAdmin(admin.ModelAdmin):
#     list_display = ['username', 'email', 'first_name', 'last_name', 'is_staff', 'is_active']
#     list_filter = ['is_staff', 'is_active']
#     search_fields = ['username', 'email', 'first_name', 'last_name']
# admin.site.register(User, CustomUserAdmin)

print("✅ Security admin cargado correctamente")