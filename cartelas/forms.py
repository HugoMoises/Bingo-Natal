from django.contrib.auth.forms import UserCreationForm


class CadastroForm(UserCreationForm):
    """Cadastro público sem campos de permissões ou grupos."""
