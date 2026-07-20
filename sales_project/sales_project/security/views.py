# security/views.py
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User, Group, Permission
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.contrib import messages
from django.shortcuts import redirect

from shared.mixins import GroupRequiredMixin
from .forms import UserRegisterForm, UserUpdateForm, GroupForm, PermissionForm


# === MIXIN BASE: SOLO ADMINISTRADOR ===
class AdminOnlyMixin(LoginRequiredMixin, GroupRequiredMixin):
    """Combina login + rol Administrador (el superusuario siempre pasa)."""
    group_required = ['Administrador']
    group_redirect_url = '/'
    group_error_message = 'Acceso denegado. Solo el Administrador puede acceder a esta sección.'


# === AUTENTICACIÓN (CBV) ===
class RegisterView(CreateView):
    """Registro público con selección de rol."""
    form_class = UserRegisterForm
    template_name = 'security/register.html'
    success_url = reverse_lazy('billing:home')

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


class SecurityLoginView(LoginView):
    """Login con CBV."""
    template_name = 'registration/login.html'


class SecurityLogoutView(LogoutView):
    """Logout con CBV."""
    pass


# === USUARIOS (solo Administrador) ===
class UserListView(AdminOnlyMixin, ListView):
    model = User
    template_name = 'security/user_list.html'
    context_object_name = 'items'
    
    def get_queryset(self):
        # Excluir superusuarios de la lista para evitar eliminarlos accidentalmente
        return User.objects.filter(is_superuser=False)


class UserUpdateView(AdminOnlyMixin, UpdateView):
    model = User
    form_class = UserUpdateForm
    template_name = 'security/user_form.html'
    success_url = reverse_lazy('security:user_list')
    
    def get_queryset(self):
        # Evitar que se edite al superusuario
        return User.objects.filter(is_superuser=False)


class UserDeleteView(AdminOnlyMixin, DeleteView):
    model = User
    template_name = 'security/confirm_delete.html'
    success_url = reverse_lazy('security:user_list')
    
    def get_queryset(self):
        # Evitar que se elimine al superusuario
        return User.objects.filter(is_superuser=False)
    
    def dispatch(self, request, *args, **kwargs):
        # Evitar que el usuario se elimine a sí mismo
        user = self.get_object()
        if user == request.user:
            messages.error(request, 'No puedes eliminar tu propio usuario.')
            return redirect('security:user_list')
        return super().dispatch(request, *args, **kwargs)


# === ROLES / GROUP (solo Administrador) ===
class GroupListView(AdminOnlyMixin, ListView):
    model = Group
    template_name = 'security/group_list.html'
    context_object_name = 'items'


class GroupCreateView(AdminOnlyMixin, CreateView):
    model = Group
    form_class = GroupForm
    template_name = 'security/group_form.html'
    success_url = reverse_lazy('security:group_list')


class GroupUpdateView(AdminOnlyMixin, UpdateView):
    model = Group
    form_class = GroupForm
    template_name = 'security/group_form.html'
    success_url = reverse_lazy('security:group_list')


class GroupDeleteView(AdminOnlyMixin, DeleteView):
    model = Group
    template_name = 'security/confirm_delete.html'
    success_url = reverse_lazy('security:group_list')
    
    def dispatch(self, request, *args, **kwargs):
        # Evitar eliminar roles críticos
        group = self.get_object()
        protected_roles = ['Administrador', 'Vendedor', 'Analista de Compras']
        if group.name in protected_roles:
            messages.error(request, f'No puedes eliminar el rol "{group.name}" porque es un rol del sistema.')
            return redirect('security:group_list')
        return super().dispatch(request, *args, **kwargs)


# === PERMISOS / PERMISSION (solo Administrador) ===
class PermissionListView(AdminOnlyMixin, ListView):
    model = Permission
    template_name = 'security/permission_list.html'
    context_object_name = 'items'
    queryset = Permission.objects.select_related('content_type')


class PermissionCreateView(AdminOnlyMixin, CreateView):
    model = Permission
    form_class = PermissionForm
    template_name = 'security/permission_form.html'
    success_url = reverse_lazy('security:permission_list')


class PermissionUpdateView(AdminOnlyMixin, UpdateView):
    model = Permission
    form_class = PermissionForm
    template_name = 'security/permission_form.html'
    success_url = reverse_lazy('security:permission_list')


class PermissionDeleteView(AdminOnlyMixin, DeleteView):
    model = Permission
    template_name = 'security/confirm_delete.html'
    success_url = reverse_lazy('security:permission_list')