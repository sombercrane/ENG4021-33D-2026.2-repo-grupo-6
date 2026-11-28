# Localiza PUC

O Localiza PUC reúne o mapa da PUC-Rio, a busca de prédios, espaços e pontos de interesse, a grade de aulas e o planejamento de trajetos internos e externos. O mapa, a busca e o planejamento de rotas são públicos.

## Executar localmente

Use Python 3.12 ou superior. Execute os comandos abaixo no PowerShell a partir da raiz do repositório.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Aplicativo\requirements.txt
Set-Location Aplicativo
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py runserver
```

Escolha uma entrada do campus ou use **Minha localização**. Pesquise `S23`, selecione o laboratório e clique em **Traçar rota**. A seleção da segunda ponta inicia o cálculo. O mapa mostra o percurso externo e o painel segue com as instruções de chegada e as plantas cadastradas. Use **Rota acessível** para recalcular com os caminhos verificados. [Abrir o mapa local](http://127.0.0.1:8000/)

O comando opcional `manage.py preparar_demonstracao` monta um exemplo interno fictício em separado. No link **Abrir prédio fictício de demonstração**, escolha **Planejar trajeto no prédio**, a entrada **Entrada de demonstração** e a sala `DEMO101`. O percurso acessível passa pelo elevador.

## Entrar no Django Admin

Use o nome de usuário de uma conta ativa da equipe. As contas criadas pelo formulário público têm acesso às funções do portal. O login do admin fica em `/admin/`, e o cabeçalho do portal também mostra **Administração** para quem já entrou com uma conta da equipe. [Abrir o Django Admin local](http://127.0.0.1:8000/admin/)

Para criar o primeiro administrador em um SQLite novo, execute na pasta `Aplicativo`.

```powershell
..\.venv\Scripts\python.exe manage.py createsuperuser
```

Para definir outra senha de uma conta existente, substitua `NOME_DO_USUARIO` pelo nome da conta. O comando solicita a senha no terminal.

```powershell
..\.venv\Scripts\python.exe manage.py changepassword NOME_DO_USUARIO
```

O SQLite padrão é `Aplicativo/db.local.sqlite3`. Um processo iniciado com `DJANGO_DB_PATH` usa o banco indicado nessa variável. Execute comandos de administração com o mesmo banco do servidor. Em desenvolvimento, uma chave de sessão é gerada em arquivo local ignorado pelo Git quando `DJANGO_SECRET_KEY` está ausente.

## Dados do campus e atualização do banco

Para atualizar um SQLite existente, aponte a variável de ambiente `DJANGO_DB_PATH` para uma cópia do arquivo e execute `manage.py migrate`. As migrações aproveitam os registros existentes e incorporam o catálogo do campus. Se o banco veio da antiga `main`, a tabela de conexões anterior fica arquivada dentro da cópia.

No admin, cadastre os pontos nos andares e vincule cada espaço a um **Ponto de acesso**. Preencha o tipo e a distância medida das conexões e marque **Validada** após conferir o trecho. Cadastre pontos nas curvas dos corredores. Para exibir o percurso sobre uma planta, carregue a imagem no campo **Imagem mapa** e informe as posições X e Y em pixels a partir do canto superior esquerdo da imagem.

Cadastre cada entrada de prédio em **Pontos externos** com latitude, longitude e o ponto interno correspondente. Use **Conexões externas** para ligar os marcos do campus. Registre a distância, as curvas do caminho e o sentido permitido. Para rotas acessíveis, confirme a passagem no local e marque **Acessibilidade verificada** nos acessos e nas conexões sem degraus. Marque também **Acessível** nos espaços atendidos.

O mapa usa as referências dos prédios para exibir locais internos sem coordenadas geográficas e sinaliza essa aproximação. A distância e o tempo total aparecem quando há cobertura para todos os trechos. Os tempos da malha cadastrada são estimados a 1,2 m/s no modo convencional e a 0,8 m/s no modo acessível.

A malha local do OpenStreetMap permite calcular trajetos convencionais nas vias mapeadas do campus. O Google Routes, quando configurado, amplia a cobertura. A ligação detalhada com o prédio depende dos acessos registrados e das conexões internas validadas. [Fontes e cobertura das rotas externas](documentacao/docs/Integracao-API-Google-Maps.md)

## Verificações e publicação

Execute na pasta `Aplicativo`.

```powershell
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
..\.venv\Scripts\python.exe manage.py test
```

Configure `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` e HTTPS para publicar. Execute `manage.py collectstatic` e sirva os diretórios de arquivos estáticos e de mídia pelo servidor web. `DJANGO_MEDIA_ROOT` permite indicar outro diretório para as imagens. A configuração de HSTS para subdomínios e preload pode ser ativada pelo operador com `DJANGO_HSTS_SECONDS`, `DJANGO_HSTS_INCLUDE_SUBDOMAINS` e `DJANGO_HSTS_PRELOAD` conforme o domínio.
