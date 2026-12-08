# Integração com o Google Routes

O mapa do campus usa Leaflet e OpenStreetMap. O Google Routes calcula trechos convencionais a pé entre as coordenadas da origem e da chegada. O painel do Localiza PUC reúne os trechos e as instruções.

## Configuração do serviço de rotas

Ative a Routes API no projeto Google Cloud e configure `GOOGLE_ROUTES_API_KEY` no ambiente do Django. Restrinja a chave à Routes API. No PowerShell, use o mesmo ambiente para configurar a chave e iniciar `manage.py runserver`. [Documentação da Routes API](https://developers.google.com/maps/documentation/routes/compute_route_directions)

Para desenhar o percurso do Google no navegador, ative a Maps JavaScript API e defina também `GOOGLE_MAPS_BROWSER_KEY`. Use uma chave distinta, restrita aos domínios autorizados e à Maps JavaScript API. A visualização da geometria do Google usa o mapa do próprio provedor na tela do Localiza PUC. Com apenas a chave de servidor, o painel mostra as instruções e as estimativas. Na publicação, disponibilize os termos de uso e a política de privacidade do serviço. [Requisitos de exibição e atribuição do Google Maps](https://developers.google.com/maps/documentation/routes/policies)

## Calcular e cadastrar percursos

No mapa, escolha um destino e uma origem. O cálculo começa assim que os dois estiverem definidos. Se o Google Routes estiver configurado, o Django consulta a Routes API no modo `WALK` e recebe distância, duração, instruções e geometria em latitude e longitude.

A malha local cobre caminhos mapeados na região da PUC-Rio. O sistema busca segmentos a até 30 m da origem e de um acesso cadastrado. Para uma chegada baseada na referência aproximada de um prédio, o limite de busca é de 35 m. A linha acompanha a via mapeada, e o painel indica o afastamento entre o fim do traçado e a referência do prédio.

O extrato de 27 de novembro de 2026 fica em `Aplicativo/dados/geografia/osm-caminhos-puc.json`. A extração exclui vias incompatíveis com a caminhada e restrições explícitas de acesso. As coordenadas e as conexões desse arquivo são dados dos colaboradores do OpenStreetMap, licenciados sob ODbL 1.0. [Fonte dos dados](https://api.openstreetmap.org/api/0.6/map.json?bbox=-43.2356,-22.9819,-43.2299,-22.9763) · [Licença ODbL](https://opendatacommons.org/licenses/odbl/1-0/)

O mapa usa o contorno do RDC mapeado no OpenStreetMap como referência. Para as salas do térreo e do subsolo, o painel mostra a orientação e a planta publicadas pelo RDC. O traçado interno detalhado depende da validação das conexões dentro do prédio. [Contorno do RDC](https://www.openstreetmap.org/way/294270217) · [Orientações e plantas do laboratório do RDC](https://www.rdc.puc-rio.br/laboratorio/)

Cadastre um **Ponto externo** com coordenadas para cada entrada usada pelos percursos de um prédio e vincule o ponto interno correspondente. Quando as duas pontas fazem parte da malha validada, o roteiro usa as conexões e os sentidos cadastrados. Separações acima de 2 m entre o traçado do provedor e uma ponta selecionada ficam explícitas no roteiro como lacunas. Os limites de aproximação de 30 m e 35 m servem para localizar um trecho mapeado, cujo comprimento pode ser exibido como parte de uma rota parcial.

O modo **Rota acessível** calcula o trecho ao ar livre pela malha verificada do campus. Uma origem GPS fora dos marcos cadastrados pode ser substituída pela seleção manual de uma entrada. Registre as condições de acessibilidade dos acessos, das conexões externas e das conexões internas no Django Admin.
