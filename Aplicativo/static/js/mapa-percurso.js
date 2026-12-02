(() => {
    const titulos = {
        interno: 'Percurso interno',
        saida: 'Saída do prédio de origem',
        externo: 'Percurso externo',
        entrada: 'Percurso no prédio de destino',
    };
    const numeros = new Intl.NumberFormat('pt-BR', {maximumFractionDigits: 1});
    const corExterna = getComputedStyle(document.documentElement).getPropertyValue('--rota-externa').trim();
    let bibliotecaGoogle;

    function elemento(tag, texto, classe) {
        const no = document.createElement(tag);
        if (texto) no.textContent = texto;
        if (classe) no.className = classe;
        return no;
    }

    function medidas(distancia, segundos) {
        const metros = distancia >= 1000 ? numeros.format(distancia / 1000) + ' km' : numeros.format(distancia) + ' m';
        if (segundos == null) return metros;
        const tempo = segundos > 0 && segundos < 60 ? 'menos de 1 min' : Math.ceil(segundos / 60) + ' min';
        return metros + ' · ' + tempo;
    }

    function apresentar(container, plano, selecionarPlantas, selecionarEntrada) {
        container.replaceChildren();
        if (plano.estado === 'ok') {
            container.append(elemento('strong', medidas(plano.distancia_m, plano.duracao_segundos) + ' estimados'));
        } else if (plano.cobertura) {
            const {distancia_m, duracao_segundos} = plano.cobertura;
            container.append(elemento('strong', 'Trechos cobertos · ' + medidas(distancia_m, duracao_segundos)));
        }
        for (const etapa of plano.etapas) {
            const cartao = elemento('article', '', 'mapa-etapa mapa-etapa--' + etapa.tipo);
            const orientacaoDeChegada = etapa.tipo === 'entrada' && etapa.erro;
            const orientacoes = etapa.orientacoes ?? [];
            const temOrientacao = orientacoes.length > 0;
            const titulo = temOrientacao ? 'Orientações de chegada' : titulos[etapa.tipo];
            const locais = orientacaoDeChegada ? etapa.destino : etapa.origem + ' → ' + etapa.destino;
            cartao.append(
                elemento('h3', titulo),
                elemento('p', locais, 'mapa-nota'),
            );
            if (etapa.erro) {
                cartao.append(elemento('p', etapa.erro));
                if (temOrientacao) {
                    const lista = elemento('ol', '', 'mapa-orientacoes');
                    for (const passo of orientacoes) {
                        const item = elemento('li', passo.texto);
                        if (passo.fonte?.startsWith('https://')) {
                            const fonte = elemento('a', 'Ver referência', 'mapa-nota');
                            fonte.href = passo.fonte;
                            fonte.target = '_blank';
                            fonte.rel = 'noopener noreferrer';
                            item.append(' ', fonte);
                        }
                        lista.append(item);
                    }
                    cartao.append(lista);
                }
                const entrada = plano.entrada_sugerida;
                if (etapa.tipo === 'externo' && entrada) {
                    const nome = entrada.nome + ' · a cerca de ' + medidas(entrada.distancia_m);
                    const usar = elemento('button', 'Usar esta portaria', 'botao botao-secundario');
                    usar.type = 'button';
                    usar.addEventListener('click', () => selecionarEntrada(entrada.id));
                    cartao.append(elemento('p', nome), elemento('p', 'Confirme a portaria se estiver nela.', 'mapa-nota'));
                    if (!entrada.acessibilidade_verificada) {
                        cartao.append(elemento('p', 'A acessibilidade desta portaria está pendente de verificação.', 'mapa-nota'));
                    }
                    cartao.append(usar);
                }
            } else {
                cartao.append(elemento('p', medidas(etapa.distancia_m, etapa.duracao_segundos)));
                if (etapa.aviso) cartao.append(elemento('p', etapa.aviso, 'mapa-nota'));
                if (etapa.provedor === 'openstreetmap') {
                    cartao.append(elemento('p', 'Caminhos mapeados no OpenStreetMap', 'mapa-nota'));
                }
                if (etapa.provedor === 'google') {
                    const atribuicao = elemento('p', 'Google Maps', 'mapa-nota');
                    atribuicao.translate = false;
                    cartao.append(atribuicao, elemento('p', 'O trajeto a pé pode incluir vias sem calçada ou passagem de pedestres.', 'mapa-nota'));
                }
                if (etapa.instrucoes.length) {
                    const detalhes = elemento('details');
                    detalhes.open = etapa.tipo !== 'externo';
                    const lista = elemento('ol');
                    for (const instrucao of etapa.instrucoes) lista.append(elemento('li', instrucao));
                    detalhes.append(elemento('summary', 'Instruções'), lista);
                    cartao.append(detalhes);
                }
            }
            if (etapa.andares?.length) {
                const rotulo = etapa.erro ? 'Localizar andar' : 'Visualizar percurso por andar';
                const ver = elemento('button', rotulo, 'botao botao-secundario');
                ver.type = 'button';
                ver.addEventListener('click', () => selecionarPlantas(etapa));
                cartao.append(ver);
            }
            container.append(cartao);
        }
    }

    function carregarGoogle(chave) {
        if (window.google?.maps?.Map) return Promise.resolve(window.google.maps);
        if (bibliotecaGoogle) return bibliotecaGoogle;
        bibliotecaGoogle = new Promise((resolver, rejeitar) => {
            const script = document.createElement('script');
            const url = new URL('https://maps.googleapis.com/maps/api/js');
            url.search = new URLSearchParams({
                key: chave, loading: 'async', callback: 'localizaPucGooglePronto', language: 'pt-BR',
            });
            const timeout = setTimeout(falha, 10000);
            function falha() {
                clearTimeout(timeout);
                script.remove();
                rejeitar(new Error('Google Maps indisponível'));
            }
            window.localizaPucGooglePronto = () => {
                clearTimeout(timeout);
                resolver(window.google.maps);
            };
            script.src = url;
            script.onerror = falha;
            document.head.append(script);
        }).catch((erro) => {
            bibliotecaGoogle = null;
            throw erro;
        });
        return bibliotecaGoogle;
    }

    function desenharGoogle(api, container, caminho, coordenadasDestino, origem) {
        container.replaceChildren();
        const pontos = caminho.map(([lat, lng]) => ({lat, lng}));
        const mapa = new api.Map(container, {
            center: pontos[0], zoom: 17, streetViewControl: false, mapTypeControl: false, fullscreenControl: false,
        });
        const limites = new api.LatLngBounds();
        for (const ponto of pontos) limites.extend(ponto);
        const destino = coordenadasDestino
            ? {lat: coordenadasDestino[0], lng: coordenadasDestino[1]}
            : pontos.at(-1);
        const partida = origem?.coordenadas
            ? {lat: origem.coordenadas[0], lng: origem.coordenadas[1]}
            : pontos[0];
        limites.extend(partida);
        limites.extend(destino);
        mapa.fitBounds(limites, 28);
        new api.Polyline({map: mapa, path: pontos, strokeColor: corExterna, strokeWeight: 5});
        new api.Circle({
            map: mapa, center: partida, radius: 5, fillColor: origem?.id === 'gps' ? '#1f71b9' : '#2d4a34',
            fillOpacity: 1, strokeColor: '#fff',
        });
        new api.Circle({map: mapa, center: destino, radius: 5, fillColor: '#b72b3f', fillOpacity: 1, strokeColor: '#fff'});
    }

    window.LocalizaPercurso = {apresentar, medidas, carregarGoogle, desenharGoogle, corExterna};
})();
