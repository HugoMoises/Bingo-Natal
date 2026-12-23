# Bingo Família Lucio

Bingo presencial com Django, Django REST Framework, SQLite e páginas HTML, CSS e JavaScript.

## Executar

No ambiente virtual existente, instale as dependências e execute as migrações.

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver
```

Abra `http://127.0.0.1:8000/` para o sorteador e `http://127.0.0.1:8000/cartelas/` para os participantes.

Para acesso na rede local, configure o IP do computador em `DJANGO_ALLOWED_HOSTS` e inicie o servidor em todas as interfaces.

```powershell
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,192.168.1.10"
.\venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

Substitua o IP pelo endereço real do computador. Os celulares precisam alcançar essa máquina pela rede e pela porta 8000.

## Uso

O organizador adiciona fotos individuais ou uma pasta. O sorteio registra a imagem no servidor antes de iniciar a animação de 7 segundos. O histórico permanece após recarregar a página.

Participantes confirmam a geração de uma cartela de 16 imagens e podem recuperá-la pelo código. As marcações ficam no navegador. A conferência de vitória consulta o histórico oficial no servidor. O reset exige digitar `RESETAR` e apaga cartelas, sorteios, imagens e arquivos de mídia.

O código da cartela contém seis caracteres, com letras maiúsculas e números. Códigos UUID antigos continuam aceitos para recuperar cartelas existentes.

## Contas e organizadores

O cadastro em `/cadastro/` é opcional. O login fica em `/login/`. Visitantes e usuários comuns podem gerar e recuperar cartelas. Apenas membros do grupo `Organizador` podem adicionar fotos, sortear, resetar e usar a conferência na página do sorteador.

Execute `python manage.py migrate` para criar os grupos `Usuario` e `Organizador`. Para promover uma conta já cadastrada, abra o shell do Django e execute os comandos abaixo, substituindo o nome de usuário.

```python
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
usuario = get_user_model().objects.get(username="nome_do_usuario")
usuario.groups.add(Group.objects.get(name="Organizador"))
```

Para retirar o acesso, use `usuario.groups.remove(Group.objects.get(name="Organizador"))`. Contas públicas nunca recebem esse grupo no cadastro. As fotos aceitas têm até 3 MiB cada.

Em produção, configure `DJANGO_DEBUG=0`, uma `DJANGO_SECRET_KEY` forte e `DJANGO_ALLOWED_HOSTS` com os domínios utilizados. Se necessário, informe origens HTTPS adicionais em `DJANGO_CSRF_TRUSTED_ORIGINS`, separadas por vírgula. A sessão e o CSRF usam cookies seguros quando `DEBUG` está desativado. O login padrão do Django não limita tentativas de senha. Configure limitação de requisições no provedor antes de expor o login publicamente.

Sem autenticação, o identificador de participante é um UUID guardado no navegador. Limpar o armazenamento ou usar outro navegador permite criar outro identificador. O código da cartela permite recuperá-la em outro dispositivo.

## Organização

- `bingo/` contém configurações e rotas do projeto.
- `cartelas/models.py` define imagens, cartelas, células e sorteios.
- `cartelas/services.py` concentra as operações transacionais.
- `cartelas/api/views.py` contém as views da API DRF baseadas em classes.
- `cartelas/api/serializers.py` valida as entradas e `representations.py` monta as respostas.
- `cartelas/api/urls.py` define as rotas da API e `authentication.py` aplica a proteção CSRF.
- `cartelas/views.py` contém as `TemplateView` das páginas HTML. Os modelos e serviços de domínio permanecem em `cartelas/models.py` e `cartelas/services.py`.
- `cartelas/templates/` e `cartelas/static/` contêm as duas interfaces.
- `media/` recebe os arquivos enviados. O avatar está nos arquivos estáticos.

A assinatura ordenada das 16 imagens tem restrição única no banco. A geração e os sorteios usam um bloqueio compartilhado. No SQLite, transações imediatas serializam as gravações. A exclusão dos arquivos do reset ocorre após a confirmação da transação.

## Testes

```powershell
.\venv\Scripts\python.exe manage.py test
```

Para testar também a concorrência com SQLite em arquivo, configure `DJANGO_TEST_DB` para um caminho de teste inexistente antes de executar os testes. O Django cria e remove esse banco.

## Hospedagem futura

### PostgreSQL e fotos na Vercel

Sem `DATABASE_URL`, o projeto usa SQLite localmente. Configure `DATABASE_URL` com a conexão PostgreSQL fornecida pelo Neon ou outro provedor. Na Vercel, a aplicação exige essa variável e usa SSL. Em ambientes locais com PostgreSQL, a URL também pode incluir `sslmode=require`.

Sem `BINGO_STORAGE`, o ambiente local usa `media/`. Na Vercel, o armazenamento muda para Blob automaticamente. Crie uma loja **Public** no Vercel Blob e conecte-a ao projeto. Configure `BLOB_READ_WRITE_TOKEN` nas variáveis de ambiente ou a autenticação OIDC com `BLOB_STORE_ID`. As URLs públicas das fotos ficam acessíveis a qualquer pessoa que as conheça. O limite de upload permanece 3 MiB por foto.

Para testar o Blob localmente, configure `BINGO_STORAGE=vercel` e as credenciais do Blob no ambiente. Nunca envie tokens ao Git. Para voltar ao armazenamento local, use `BINGO_STORAGE=local` com um banco que contenha caminhos locais.

Em um banco novo, execute `python manage.py migrate` com `DATABASE_URL` apontando para o banco desejado. Para levar o bingo existente, exporte primeiro os dados do SQLite local com `python manage.py dumpdata cartelas --indent 2 -o cartelas-export.json`. Após migrar o PostgreSQL vazio, importe com `python manage.py loaddata cartelas-export.json` usando a conexão de destino. O arquivo contém caminhos locais e pode conter dados de participantes. Guarde-o fora do Git.

Depois de importar os dados, na máquina que contém a pasta `media/`, configure a conexão PostgreSQL de destino, `BINGO_STORAGE=vercel` e as credenciais do Blob. Confira a quantidade de fotos com `python manage.py enviar_fotos_blob`. Execute `python manage.py enviar_fotos_blob --executar` para copiá-las e atualizar as URLs no banco. O comando preserva os arquivos locais e pode ser executado novamente. Use `--media-root CAMINHO` se necessário. Faça backup antes de importar dados de um bingo existente.

Use bancos separados para Preview e Production. Após configurar as variáveis, execute as migrações antes de liberar o site. Os comandos acima usam as variáveis do processo; arquivos `.env` não são carregados automaticamente.

Configure `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` e `DJANGO_ALLOWED_HOSTS` no ambiente de produção. Será necessário configurar HTTPS, arquivos estáticos e armazenamento persistente de mídia e banco. O servidor de desenvolvimento não deve ser usado em produção.

As rotas de organização são públicas por definição do projeto. Em uma rede pública, restrinja o acesso à organização antes de publicar o sistema.
