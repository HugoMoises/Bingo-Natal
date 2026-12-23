from rest_framework.permissions import BasePermission


class OrganizadoresApenas(BasePermission):
    message = "Acesso restrito ao organizador."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and
                    user.groups.filter(name="Organizador").exists())
