# Localiza PUC

O Localiza PUC reúne o mapa da PUC-Rio, a busca de prédios, espaços e pontos de interesse, a grade de aulas e o planejamento de trajetos internos e externos. O mapa, a busca e o planejamento de rotas são públicos.

## Executar localmente

Use Python 3.12 ou superior. A instalação foi verificada com Python 3.13.17, Django 6.1.2, Pillow 13.0.0 e tzdata 2026.5. Execute os comandos abaixo no PowerShell a partir da raiz do repositório.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Aplicativo\requirements.txt
Set-Location Aplicativo
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py runserver
```

Escolha uma entrada do campus ou use **Minha localização**. Pesquise `S23`, selecione o laboratório e clique em **Traçar rota**. A seleção da segunda ponta inicia o cálculo. O mapa mostra o percurso externo e o painel segue com as instruções de chegada e as plantas cadastradas. Use **Rota acessível** para recalcular com os caminhos verificados. [Abrir o mapa local](http://127.0.0.1:8000/)

Se o trecho acessível ficar indisponível a partir do GPS, o painel pode sugerir uma portaria a até 30 m. Use **Usar esta portaria** para recalcular a partir dela se você estiver nesse acesso.

O comando opcional `manage.py preparar_demonstracao` monta um exemplo interno fictício em separado. No link **Abrir prédio fictício de demonstração**, escolha **Planejar trajeto no prédio**, a entrada **Entrada de demonstração** e a sala `DEMO101`. O percurso acessível passa pelo elevador.

## Minha grade

Entre no portal e cadastre as aulas em **Minha grade** com disciplina, turma opcional, dias, horários e sala. Se o espaço ainda precisa ser cadastrado ou identificado, salve o código da sala e corrija o vínculo quando tiver a informação. A grade mantém uma ocorrência para cada dia selecionado, e a edição de uma ocorrência vale para aquele dia.

O mapa e a grade mostram as aulas em andamento e as próximas no horário de São Paulo, incluindo os conflitos que exigem escolher uma aula. **Ir para a sala** define o espaço vinculado como destino. A origem e a opção de rota acessível da aba do mapa ficam disponíveis ao alternar entre as duas telas. Uma localização GPS salva na aba pode ser retomada por até cinco minutos.

As estimativas automáticas da grade usam a malha local. A seleção da sala no mapa calcula o roteiro com os provedores disponíveis. A interface informa o tempo dos trechos cobertos, a falta de previsão para chegar à sala quando houver lacunas e quando o tempo calculado ultrapassar o início da aula.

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

Para atualizar um SQLite existente, faça uma cópia consistente com o backup do SQLite. Aponte `DJANGO_DB_PATH` para a cópia e execute `manage.py migrate` para validar a atualização antes de migrar o banco usado pelo servidor. As migrações aproveitam os registros existentes. Em um banco novo, também carregam o catálogo do campus. Se o banco veio da antiga `main`, a tabela de conexões anterior fica arquivada dentro da cópia.

No admin, cadastre os pontos nos andares e vincule cada espaço a um **Ponto de acesso**. Preencha o tipo e a distância medida das conexões e marque **Validada** após conferir o trecho. Cadastre pontos nas curvas dos corredores. Para exibir o percurso sobre uma planta, carregue a imagem no campo **Imagem mapa** e informe as posições X e Y em pixels a partir do canto superior esquerdo da imagem.

O campo **Planta publicada** aceita uma imagem, um PDF ou uma página com a planta de referência do pavimento. Use **Título da planta publicada** para identificar o setor quando a planta for parcial. Essas referências aparecem na página do andar e no roteiro, e o traçado em pixels usa a imagem cadastrada no campo **Imagem mapa**.

Há referências do subsolo e do térreo do RDC, do corredor do 1º e do 4º andares do Leme e do corredor do 1º andar da Ala Kennedy. As figuras do Leme e do Kennedy vêm de um estudo de mapeamento e cobrem parte dos respectivos pavimentos. [Plantas do RDC](https://www.rdc.puc-rio.br/laboratorio/) · [Leme, 1º andar](https://www.maxwell.vrac.puc-rio.br/23357/23357_6.PDF#page=21) · [Leme, 4º andar](https://www.maxwell.vrac.puc-rio.br/23357/23357_6.PDF#page=20) · [Kennedy, 1º andar](https://www.maxwell.vrac.puc-rio.br/23357/23357_6.PDF#page=22)

Cadastre cada entrada de prédio em **Pontos externos** com latitude, longitude e o ponto interno correspondente. Use **Conexões externas** para ligar os marcos do campus. Registre a distância, as curvas do caminho e o sentido permitido. Para rotas acessíveis, confirme a passagem no local e marque **Acessibilidade verificada** nos acessos e nas conexões sem degraus. Marque também **Acessível** nos espaços atendidos.

O mapa usa as referências dos prédios para exibir locais internos sem coordenadas geográficas e sinaliza essa aproximação. Quando há lacunas, a interface informa a distância e o tempo dos trechos cobertos. Os tempos da malha cadastrada são estimados a 1,2 m/s no modo convencional e a 0,8 m/s no modo acessível.

A malha local do OpenStreetMap permite calcular trajetos convencionais nas vias mapeadas do campus. O Google Routes, quando configurado, amplia a cobertura. A ligação detalhada com o prédio depende dos acessos registrados e das conexões internas validadas. [Fontes e cobertura das rotas externas](documentacao/docs/Integracao-API-Google-Maps.md)

Em **Espaços** no Django Admin, use **Publicado** para controlar a presença no catálogo e nos percursos. O cadastro `BAN-L-01-F` está em revisão porque o vínculo aponta para o 1º andar e a descrição indica o 2º. Confirme o pavimento antes de republicá-lo.

### Dados de campo pendentes

As salas `L120` e `L122` ficam no 1º andar do Cardeal Leme. A chegada usa o hall dos elevadores nos pilotis, ao lado do Bar das Freiras. Para fechar o roteiro, registre o ponto exato de entrada, a ligação com as portarias, a subida, as curvas dos corredores e a porta de cada sala. Meça os trechos e confirme as condições de passagem antes de validar o percurso acessível. [Referência do hall](https://www.mat.puc-rio.br/informacoes) · [Planta parcial do 1º andar](https://www.maxwell.vrac.puc-rio.br/23357/23357_6.PDF#page=21)

O IMA, o Padre Pedro Velloso e o Van de Graaff têm posições aproximadas com base nos contornos no OpenStreetMap. A malha já permite chegar à região do IMA e do Padre Pedro Velloso. O Van de Graaff precisa de uma ligação entre a via mapeada e a entrada, e o Edifício Metro ainda precisa de coordenadas. [IMA](https://www.openstreetmap.org/way/608542293) · [Padre Pedro Velloso](https://www.openstreetmap.org/way/308958460) · [Van de Graaff](https://www.openstreetmap.org/way/308926691)

O registro `BAN-L-01-F` tem aviso de localização pendente. O vínculo indica o 1º andar do Leme e a descrição cita o 2º. A confirmação do andar e da porta deve ser feita no local.

## Verificações e publicação

Execute na pasta `Aplicativo`.

```powershell
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
..\.venv\Scripts\python.exe manage.py test
```

Configure `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` e HTTPS para publicar. Execute `manage.py collectstatic` e sirva os diretórios de arquivos estáticos e de mídia pelo servidor web. `DJANGO_MEDIA_ROOT` permite indicar outro diretório para as imagens. A configuração de HSTS para subdomínios e preload pode ser ativada pelo operador com `DJANGO_HSTS_SECONDS`, `DJANGO_HSTS_INCLUDE_SUBDOMAINS` e `DJANGO_HSTS_PRELOAD` conforme o domínio.
