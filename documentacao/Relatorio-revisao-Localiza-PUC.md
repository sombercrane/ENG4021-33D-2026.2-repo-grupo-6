# Relatório de revisão do Localiza PUC

**27 de novembro de 2026**

## Diagnóstico inicial

A referência local de `origin/main` (`c4d0182`) tem dois erros de sintaxe que bloqueiam a demonstração. A branch aberta, `feature/p5-rota-acessivel` (`8f2479b`), inicia e passa nos testes automatizados, com falhas de busca e lacunas nos dados de navegação. A revisão cobre o aplicativo Django, o SQLite entregue e os requisitos de localização e navegação da Sprint 2. [Requisitos da Sprint 2](docs/Sprint%202/Pedro%20Sanchez/Lista%20deRequisitos%20Funcionais%20e%20n%C3%A3o%20Funcionais%20-%20Pedro.docx)

## Erros que bloqueiam a demonstração

### O Django não inicia na main

Em `buscar_rota`, a resposta `JsonResponse({` começa na linha 716 e fica aberta quando começam os imports da rota externa. O Python retorna `SyntaxError: '{' was never closed` ao importar o módulo de views. O Django interrompe a inicialização e os testes. Fechar a resposta antes dos imports permite carregar as URLs. Em uma cópia temporária com esse ajuste, `manage.py check` passou. [views.py na main, linha 716](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/dados/views.py#L716)

### O mapa interativo também falha na main

O arquivo `mapa-leaflet.js` contém uma implementação interrompida dentro de `L.divIcon` e trechos duplicados. A análise de sintaxe retorna `Unexpected identifier 'modeloCartao'` no segundo `const modeloCartao`, na linha 93. Mesmo após o reparo no Django, esse erro impede o mapa interativo de rodar e deixa a página com a imagem estática. Consolidar a inicialização e a criação dos marcadores em uma única implementação. Depois, abrir o mapa no navegador e conferir os pins, o cartão de um espaço e a origem do trajeto. [mapa-leaflet.js na main, linha 82](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/static/js/mapa-leaflet.js#L82) · [Template do mapa na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/templates/mapa/leaflet.html#L3)

## Falhas de navegação e cobertura dos dados

### As rotas internas não têm cobertura demonstrável — prioridade alta

O SQLite da `origin/main` tem **124 conexões**, com distância preenchida em **55** e **nenhuma marcada como validada**. O cálculo só usa conexões validadas. Uma consulta entre dois pontos que tinham uma conexão cadastrada retornou 404 na cópia de diagnóstico. Na branch aberta, o banco local tem **zero conexões internas**, **zero acessos externos** e **zero espaços vinculados a um ponto de acesso**. Nenhuma das duas bases tem uma planta vinculada a um andar. [Filtro de conexões na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/dados/rotas.py#L22) · [Cadastro de dados na branch aberta](../README.md)

Para uma demonstração, cadastrar e verificar presencialmente pelo menos um percurso completo entre uma entrada e uma sala. Preencher os pontos de acesso, as conexões e suas distâncias, carregar as plantas dos andares envolvidos e conferir as instruções geradas com os dados da entrega.

### O cálculo acessível da main ignora a condição da sala — prioridade alta

Ao solicitar uma rota acessível em `/buscar-rota/`, a aplicação devolveu um percurso até um espaço cadastrado com `acessivel=False`. O teste usou uma conexão fictícia validada e marcada como acessível. O cálculo da `origin/main` filtra as conexões e deixa de verificar a condição do destino. A regra da branch aberta já considera esse dado. Aplicar a verificação do espaço de destino e testar um percurso acessível e um caso em que o destino esteja marcado como inacessível. [Cálculo na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/dados/rotas.py#L17) · [Cálculo na branch aberta](../Aplicativo/dados/rotas.py#L17)

### A busca e os filtros falham em fluxos do mapa — prioridade alta

Na branch aberta, uma busca por código válido com prédio e andar selecionados e uma busca por um termo inexistente devolveram a mesma lista de **10 prédios** da página sem filtros. A tela `/search/`, usada pelo menu **Pesquisa**, mostra resultados fixos. Links como `search.html` e `rdc.html` levaram a páginas 404. Aplicar os filtros aos dados enviados ao mapa e encaminhar os links de busca para as rotas Django ativas. [View do mapa na branch aberta](../Aplicativo/dados/views.py#L30) · [Template de pesquisa na branch aberta](../Aplicativo/templates/search.html#L34)

Na `origin/main`, a busca por código funcionou na cópia de diagnóstico. A pesquisa por “Entrada” retornou zero resultados e zero sugestões, embora existam **16 pontos** com esse termo no nome. Incluir os pontos de interesse na pesquisa e nas sugestões para cobrir os casos de entradas, elevadores e outros locais cadastrados como pontos. [Filtros na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/dados/views.py#L113) · [Sugestões na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/dados/views.py#L526)

### O login perde o destino Minha grade — prioridade média

Nas duas versões, abrir `/grade/` sem sessão leva a `/login/?next=/grade/`. Depois de um login válido, o usuário vai para o mapa. Preservar `next` no formulário e redirecionar para o destino interno após validar a URL. O cadastro de uma aula em dois dias, a edição e a remoção funcionaram na branch aberta com dados fictícios. [Login na branch aberta](../Aplicativo/dados/views.py#L239) · [Login na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/dados/views.py#L325)

## Integração e instalação

### As duas versões de conexões têm migrações incompatíveis — prioridade alta

A `origin/main` e a branch aberta definem modelos diferentes para `Conexao`. A simulação de merge encontrou conflitos em views e arquivos do mapa. Ao reunir as migrações em uma cópia temporária, o Django detectou duas migrações finais no app `dados`, `0008_merge_grade_acessibilidade` e `0009_alter_conexao_acessivel`. As duas sequências criam a tabela de conexões com colunas diferentes. Para incorporar a branch, definir um modelo único, planejar a migração dos dados já cadastrados e testar uma instalação limpa e uma atualização de cópia do banco existente. [Criação de Conexao na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/dados/migrations/0006_conexao.py#L14) · [Criação de Conexao na branch aberta](../Aplicativo/dados/migrations/0005_conexoes_internas.py#L20)

### A instalação depende de um ambiente já preparado — prioridade média

O README da `origin/main` contém apenas o título. As instruções da branch aberta começam com o ambiente Django já ativo. O aplicativo não tem um arquivo versionado de dependências Python. Documentar as versões suportadas, a instalação de Django e Pillow, a execução das migrações, a carga de dados de demonstração e as variáveis de ambiente da integração externa. [README na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/README.md) · [README na branch aberta](../README.md)

### A configuração atual é de desenvolvimento — antes de publicar

O Django está com `DEBUG=True` e uma `SECRET_KEY` versionada. O SQLite versionado na `origin/main` inclui duas contas administrativas. Para disponibilizar o site publicamente, configurar os valores de produção pelo ambiente e distribuir dados de demonstração sem contas administrativas. [Configuração Django](../Aplicativo/config/settings.py#L19) · [Banco versionado na main](https://github.com/sombercrane/ENG4021-33D-2026.2-repo-grupo-6/blob/c4d0182afb11cc0708f110b1288b61a1df079f11/Aplicativo/db.sqlite3)

## Verificações executadas

- Na branch aberta, o Django 6.1.2 passou no `manage.py check`, no `makemigrations --check --dry-run` e nos **30 testes** de `manage.py test dados`.
- Na cópia de diagnóstico da `origin/main`, após fechar a resposta JSON, os **4 testes** existentes passaram. Eles verificam a visualização de andares. As falhas adicionais apareceram em requisições ao aplicativo com os dados da entrega e na análise do JavaScript.
- As verificações usaram o cliente de testes do Django, consultas ao SQLite e análise de sintaxe. As chamadas reais ao Google, o layout em celulares e as condições físicas dos percursos exigem verificação própria.

## Correções aplicadas na branch de trabalho

O Django gerava uma chave aleatória diferente a cada execução de desenvolvimento. Com um SQLite isolado, o login do admin abriu o painel em um processo e voltou a pedir autenticação no segundo com o mesmo cookie. A chave agora fica em um arquivo local ignorado pelo Git quando o ambiente não fornece uma. O Edge confirmou que a sessão administrativa sobrevive a um reinício. O login público retorna à grade quando esse era o destino solicitado. Cadastro e logout também foram testados.

O mapa Leaflet é a página inicial e carrega os locais do banco. As duas entradas gerais usam as coordenadas registradas no piloto. Os cartões indicam quando a posição é a referência aproximada do prédio e mostram código, andar, tipo, descrição, acessibilidade e foto quando cadastrados. A pesquisa oferece sugestões por nome, sigla, código e categoria. Os filtros por categoria, prédio e andar atualizam os marcadores e os resultados na própria página. GPS, precisão, origem manual e destino têm marcadores próprios.

O roteiro seleciona os acessos dos prédios e calcula a saída interna, o trecho externo e a entrada até o destino. O cálculo interno e a malha externa usam o menor caminho pelas conexões validadas. A geometria do Google Routes é exibida no Google Maps quando a chave de navegador está configurada. A geometria cadastrada do campus aparece no Leaflet. O modo acessível exige verificação dos acessos e das conexões e exclui escadas internas e externas. O painel apresenta instruções, distância, tempo e o trecho de cada andar. Quando a cobertura é parcial, identifica as lacunas e os trechos disponíveis. [Política de exibição da Routes API](https://developers.google.com/maps/documentation/routes/policies)

A busca por banheiro, banheiro acessível, elevador, entrada e alimentação compara as distâncias dos percursos cadastrados. Quando só há coordenadas suficientes para estimar a proximidade, o painel identifica a distância em linha reta. Os cartões abrem páginas dinâmicas de prédio, andar e espaço. As URLs legadas de buscas encaminham para o mapa. `home.html` e `search.html` foram identificados como versões legadas fora do fluxo atual.

### Arquivos alterados

- Sessões, administração e banco em `.gitignore`, `Aplicativo/config/settings.py`, `Aplicativo/dados/admin.py`, `models.py` e as migrações `0011_navegacao_campus.py` e `0012_tipo_de_conexao_externa.py`.
- Busca, rotas e plantas em `Aplicativo/config/urls.py`, `Aplicativo/dados/forms.py`, `views.py`, `views_mapa.py`, `views_rotas.py`, `rotas.py`, `rotas_externas.py`, `roteiro.py` e `plantas.py`.
- Interface em `Aplicativo/templates/Mapa-HTML.html`, `mapa/leaflet.html`, `mapa/resultados.html`, `base.html`, `base_predio.html`, `espaco.html` e `predios/rota.html` e `percurso_interno.html`. Os estilos e scripts ficam em `Aplicativo/static`, que também inclui o Leaflet 1.9.4 e sua licença.
- Testes em `Aplicativo/dados/test_portal.py`, `test_roteiro.py` e `test_rotas_externas.py`. Os passos de instalação, administração e configuração estão no README e na documentação da integração. [README](../README.md) · [Integração com Google Routes](docs/Integracao-API-Google-Maps.md)

### Verificação da entrega

- `manage.py check` passou e `manage.py makemigrations --check --dry-run` não indicou alterações pendentes. `manage.py test` passou com 51 testes.
- `manage.py runserver` serviu o mapa, o admin e os estáticos na porta 8000. No Edge foram testados GPS permitido e recusado, seleção de entrada e de ponto no mapa, pesquisa por código, sigla e banheiro, filtros sem recarga, cartões, instruções, mudança de origem, limpeza de rota e alternância de andares. As verificações incluíram telas de 1440 e 390 px, falha simulada do mapa de fundo, 80 requisições locais sem erros HTTP e console sem exceções de JavaScript.
- O teste de autenticação com uma conta isolada abriu o admin, reiniciou o Django e abriu o painel com a sessão anterior. A suíte cobre CRUD por superusuário, restrição a contas comuns e exclusão bloqueada de um ponto usado por um espaço.
- Os testes de rota usaram registros isolados para percursos no mesmo andar, entre andares e entre prédios. Também cobriram a ligação da entrada do campus até uma sala, mudança de escada para elevador, percurso externo dirigido, falha do Google, ausência de cobertura acessível e chegada externa distante do acesso. O teste com a Routes API usou respostas controladas. A chamada real e a visualização do Google Maps dependem das chaves do ambiente.
- O SQLite local recebeu as migrações após cópia de segurança. A comparação com a cópia confirmou os registros de usuários, prédios, andares, espaços, pontos, conexões e aulas. O SQLite passou em `integrity_check` e `foreign_key_check`. Uma cópia da versão anterior também foi migrada e verificada.

## Auditoria do catálogo da prévia

O banco local e a cópia da prévia passaram no `integrity_check` do SQLite e apresentaram zero violações de chave estrangeira. Após a migração `0014`, a prévia tinha **16 prédios, 97 andares, 50 espaços e 143 pontos internos**. Essa contagem excluía o prédio fictício de demonstração. Dez prédios e 26 andares tinham espaços cadastrados. O mapa institucional também identifica locais ausentes do catálogo, como o Edifício Van de Graaff, o LabSem, o ITUC e o Edifício Padre Pedro Velloso. A relação completa de salas por andar ainda é necessária para medir a cobertura do campus inteiro. [Mapa do campus no Anuário PUC-Rio](https://nucleodememoria.vrac.puc-rio.br/sites/default/files/2026-01/ebook_anuario-2024.pdf#page=17)

O traçado externo passou de **13 para 16 prédios** e de **41 de 46 para 50 de 50 espaços registrados**, a partir de cada uma das duas entradas cadastradas. A prévia calcula a rota convencional sobre os caminhos do OpenStreetMap e sinaliza a distância entre o fim da linha e a referência do prédio. GPS e pontos selecionados no mapa dependem de proximidade a um caminho conectado. [Procedência da malha e limites de aproximação](docs/Integracao-API-Google-Maps.md)

No caso do Espaço Academy, a referência antiga do Edifício Padre Laércio ficava a cerca de 77 m do caminho mapeado mais próximo. A referência corrigida fica no contorno do prédio junto ao Ginásio. O mapa desenha cerca de 324 m a partir da Entrada 1 e mostra a orientação do 3º andar. A linha termina em um caminho a cerca de 22 m da referência do prédio. O acesso exato e a ligação interna até a sala continuam pendentes. [Contorno no OpenStreetMap](https://www.openstreetmap.org/way/308094609) · [Orientação oficial do ECOA](https://instituto.ecoa.puc-rio.br/como-chegar-ecoa/)

O RDC ganhou as salas **S10 e S11** no subsolo e **T01 e T04** no térreo. A interface abre a planta institucional do andar como referência, acompanhada da orientação de chegada. O traçado interno sobre a planta depende das posições e das conexões verificadas. [Inventário de salas do RDC](https://www.rdc.puc-rio.br/laboratorio/) · [Planta do térreo](https://www.rdc.puc-rio.br/wp-content/uploads/2024/08/Lab_Terreo_2024-1.jpg) · [Planta do subsolo](https://www.rdc.puc-rio.br/wp-content/uploads/2024/08/Lab_Subsolo_2024-1.jpg)

| Prédio | Andares | Espaços | Espaços com ponto de acesso interno | Conexões internas | Da Entrada 1 | Da Entrada 2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cardeal Leme | 14 | 17 | 1 | 17 | 142 m | 431 m |
| Amizade, Ala Frings | 9 | 6 | 6 | 15 | 108 m | 396 m |
| Amizade, Ala Kennedy | 9 | 8 | 8 | 19 | 80 m | 369 m |
| Padre Leonel Franca | 14 | 1 | 1 | 7 | 544 m | 499 m |
| IAG | 6 | 1 | 1 | 11 | 261 m | 458 m |
| Rio Datacentro (RDC) | 4 | 11 | 7 | 17 | 269 m | 558 m |
| Luiz Cyrillo Fernandes | 5 | 1 | 1 | 5 | 202 m | 222 m |
| Paulo Cunha, Artes e Design | 4 | 0 | 0 | 3 | 193 m | 214 m |
| Casa de Inovação, Espaço Francisco | 3 | 2 | 2 | 4 | 262 m | 327 m |
| Solar Grandjean de Montigny | 3 | 1 | 1 | 5 | 298 m | 366 m |
| Padre Laércio | 10 | 2 | 2 | 7 | 324 m | 47 m |
| Garagem | 6 | 0 | 0 | 3 | 240 m | 49 m |
| Instituto Gênesis | 2 | 0 | 0 | 4 | 142 m | 191 m |
| Igreja do Sagrado Coração de Jesus | 1 | 0 | 0 | 2 | 311 m | 408 m |
| Ginásio | 2 | 0 | 0 | 2 | 222 m | 70 m |
| Edifício Behring | 5 | 0 | 0 | 3 | 252 m | 320 m |
| **Total** | **97** | **50** | **30** | **124** | | |

As distâncias da tabela são estimativas apenas dos trechos desenhados sobre a malha de caminhada. Os acessos ao campus usam as duas coordenadas do piloto. Cada rota testada termina perto do prédio e aparece como parcial na prévia.

**Dados pendentes para chegar à porta da sala.** Faltam entradas georreferenciadas vinculadas aos pontos internos dos prédios e pontos de acesso para 20 dos 50 espaços. Nenhum espaço tem coordenadas geográficas próprias. Das 124 conexões internas, 55 têm distância preenchida e zero foram validadas. O banco também tem zero conexões externas cadastradas na malha verificada do campus. A rede de caminhada do OpenStreetMap cobre o traçado externo convencional. As rotas acessíveis dependem do cadastro e da verificação de acessos, rampas, elevadores e demais trechos.

A migração `0014_revisar_catalogo_do_campus` foi aplicada à cópia de teste da prévia, com backup do SQLite. Os 57 testes passaram. No Edge, o Academy ganhou traçado automático a partir das duas entradas e de uma posição GPS simulada, com somente o pin do destino. No mesmo teste, o S23 e o T04 abriram as plantas de referência dos respectivos andares. [Prévia do Espaço Academy](http://127.0.0.1:8001/?destino=espaco-40)

## Salas de aula do Leme e do Edifício da Amizade

Os três locais tinham duas salas de aula cadastradas cada. No Leme, eram `540/542L` e `544/546L`, ambas documentadas pelo Departamento de Informática no 5º andar. No Kennedy, eram `K117` e `K123`. No Frings, eram `308F` e `406F`. A tabela exclui a sala de teste `TESTE01` do Leme e os registros do prédio fictício de demonstração. [Sala 540/542L](https://suporte.inf.puc-rio.br/molde/corpo_menu.php?link=info%2Fs540l.htm) · [Sala 544/546L](https://suporte.inf.puc-rio.br/molde/corpo_menu.php?link=info%2Fs544l.htm)

| Prédio ou ala | Salas de aula antes | Salas de aula na prévia atual | Espaços de todos os tipos na prévia |
| --- | ---: | ---: | ---: |
| Cardeal Leme | 2 | 26 | 42 |
| Kennedy | 2 | 7 | 13 |
| Frings | 2 | 11 | 17 |

A migração `0015_revisar_salas_do_leme_e_da_amizade` acrescentou **38 salas de aula** e quatro outros espaços documentados. Entre os exemplos estão a sala `L252` do Leme, a `K112` do Kennedy e a `F402` do Frings. A carga usa grades, editais e programações públicos. Os registros que informam apenas o código usam a numeração para identificar o andar. O PDI da universidade informa 169 salas de aula no campus, e a prévia tem 47 do tipo sala de aula. [Ciclo Básico do CTC](https://www.cbctc.puc-rio.br/Paginas/MeuCB/Noticias.aspx?id=732) · [Eletivas de Comunicação](https://www.estudosdemidia.com.puc-rio.br/media/filemanager/eletivas%202023_JOR-7dez.pdf) · [Disciplinas de Arquitetura e Urbanismo](https://www.dau.puc-rio.br/graduacao-disciplinas/) · [PDI da PUC-Rio, seção 8.2](https://puc-rio.br/sobrepuc/cpa/download/PDI-2023-2027-PUBLICO-aprovado-CEP-24-06-26.pdf)

O banheiro `BAN-F-01-F` estava associado ao 1º andar do Leme, apesar de o nome, a descrição e o código apontarem para o Frings. O mesmo registro agora está associado ao 1º andar do Frings. O auditório B6 passou do 8º para o 6º andar da mesma ala, com o ponto interno do andar anterior desvinculado. O B8 foi cadastrado no 8º andar. O banheiro feminino `BAN-L-01-F` ainda tem uma divergência entre a descrição do 2º andar e o vínculo com o 1º andar do Leme, que exige confirmação do local. [Edital que localiza o B6](https://www.puc-rio.br/sobrepuc/depto/dar/transferencias/pdf/2026_2/edital_direito.pdf) · [Edital que localiza o B8](https://www.puc-rio.br/ensinopesq/ccpg/download/editais/mestrado_historia.pdf)

A busca aceita `L252` ou `252L`, `406F` ou `F406`, e encontra as salas com códigos compostos ao digitar apenas um dos números, como `L540`. As etapas de chegada ao Frings e ao Kennedy incluem as referências publicadas para encontrar seus elevadores e escadas. [Orientação do Departamento de Comunicação](https://www.com.puc-rio.br/com-infraestrutura/)

Os **91 espaços reais** foram testados a partir de cada entrada. Todos têm traçado externo parcial até a vizinhança do prédio ou da ala. O trajeto até a sala continua dependendo do cadastro dos acessos e das conexões internas. Os 60 testes passaram, e a busca e o destino do banheiro foram conferidos no Edge. A carga foi aplicada à cópia de teste da prévia com backup do SQLite. [Prévia da sala L252](http://127.0.0.1:8001/?destino=espaco-72) · [Prévia do banheiro do Frings](http://127.0.0.1:8001/?destino=espaco-30)

## Interface compartilhada e percurso interno

O fundo do portal é branco. A barra e as ações usam verde-mata, os cartões de pesquisa e conta usam verde-claro e o painel de trajetos usa tons de areia. A navegação do mapa, da busca, da grade e da conta vem de um componente compartilhado pelo `base.html` e pelo painel administrativo. Login, cadastro e a confirmação de saída da administração usam o mesmo layout e o `base.css`. A saída pelo site retorna ao mapa e confirma o encerramento da sessão. [Identidade visual](docs/Sprint%202/Thiago%20Prado/Identidade%20Visual%20do%20Projeto.pdf)

Um percurso interno validado pode ser apresentado por andar mesmo quando a entrada ainda precisa de georreferenciamento. O roteiro mantém explícita a ligação pendente com o traçado externo. A L122, no 1º andar do Cardeal Leme, tem orientação de chegada pelos pilotis junto ao Auditório Padre Anchieta. O estudo público do corredor apresenta uma planta parcial sem os números das salas. A porta da L122 e as conexões a partir da entrada ainda precisam ser mapeadas e validadas. [Mapa institucional dos pilotis](https://www.puc-rio.br/vemnapucrio/downloads/mapa_campus_puc-rio.pdf) · [Planta parcial do 1º andar do Leme](https://www.maxwell.vrac.puc-rio.br/23357/23357_6.PDF#page=21) · [Prévia da L122](http://127.0.0.1:8001/?destino=espaco-52)

A orientação do Leme foi aplicada à cópia da prévia pela migração `0016_orientar_chegada_ao_leme`. Os 63 testes passaram. No Edge, as telas públicas foram conferidas em larguras de 320 e 390 px. Também foram verificados o retorno à grade após o login, o aviso de sessão encerrada, o acesso administrativo e o desenho de um percurso fictício com plantas de dois andares.

## Inventário do campus em 1º de dezembro de 2026

O banco local recebeu os 425 registros conferidos no CSV, na planilha e no PDF. As migrações `0023` e `0024` reproduzem a carga em outros bancos. O catálogo local ganhou 106 espaços e quatro prédios e agora tem 311 espaços, 104 andares e 21 prédios. A carga corrigiu as referências do Bandejão, do acervo CETUC e do Instituto Gênesis. Os arquivos locais são `Aplicativo/db.local.sqlite3` e `Aplicativo/db.antes-inventario-20261201-184854-407557.sqlite3`. [Migração de dados](../Aplicativo/dados/migrations/0024_importar_inventario_do_campus.py)

O Django Admin exibe os dados e as fontes em **Registros do inventário**. A busca exibe os 165 itens que ficaram como referência com as informações e ressalvas publicadas. Os quatro prédios novos ainda precisam de coordenadas para o traçado externo.

O SQLite passou nas verificações de integridade e de chaves estrangeiras. O `manage.py check` e a conferência de migrações passaram. Dos 90 testes, 88 passaram. Os dois testes que falharam esperam que `rota-etapas` não apareça quando a cobertura do percurso interno é insuficiente. As mesmas falhas foram reproduzidas com as migrações até `0022`. [Testes de rotas internas](../Aplicativo/dados/test_rotas.py)

## Retomada em 3 de dezembro de 2026

O commit `f307b85`, na branch `feature/p5-rota-acessivel`, reúne o inventário e as correções de busca, GPS e orientações de chegada. O SQLite local está migrado até `0027`. A busca prioriza a sede atual do Gênesis. `TESTE01` e `BAN-L-01-F` estão despublicados e disponíveis no admin. Backup local anterior às correções em `Aplicativo/db.antes-rotas-20261202-101139-025652.sqlite3`.

Os 95 testes do Django passaram, assim como o teste isolado do botão **Usar esta portaria** em JavaScript. O fluxo também passou no Edge com GPS simulado, incluindo a confirmação da portaria e o recálculo da rota acessível. A malha local gera um traçado aproximado para 18 dos 20 prédios a partir de cada portaria. O mapa já inclui o IMA, o Padre Pedro Velloso e o Van de Graaff.

No Leme, use o hall dos elevadores nos pilotis como referência para levantar o acesso georreferenciado, a subida e os corredores até as portas da `L120` e da `L122`. Registre as distâncias e verifique as condições de acessibilidade. Também falta confirmar a posição do Edifício Metro, a ligação externa ao Van de Graaff e o pavimento do banheiro `BAN-L-01-F` antes de republicá-lo. [Referência dos pilotis](https://www.mat.puc-rio.br/informacoes)
