def acesso_organizador(request):
    user = request.user
    return {"eh_organizador": bool(user.is_authenticated and user.is_active and
                                   user.groups.filter(name="Organizador").exists())}
