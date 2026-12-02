(() => {
    const porId = (id) => document.getElementById(id);
    const portal = porId('mapa-portal');
    if (!portal) return;

    const config = JSON.parse(porId('mapa-config').textContent);
    const filtro = porId('mapa-filtros');
    const busca = porId('mapa-busca');
    const sugestoes = porId('mapa-sugestoes');
    const resultados = porId('mapa-resultados');
    const cartaoAvulso = porId('mapa-local-selecionado');
    const elemento = porId('mapa-interativo');
    const estatico = porId('mapa-estatico');
    const avisoTiles = porId('mapa-tiles-aviso');
    const googleMapa = porId('mapa-google');
    const avisoGoogle = porId('mapa-provedor-aviso');
    const painelPlantas = porId('mapa-plantas');
    const rotaForm = porId('mapa-rota');
    const rotaResultado = porId('mapa-rota-resultado');
    const rotaAviso = porId('mapa-rota-aviso');
    const acessivel = porId('mapa-acessivel');
    const seletorOrigem = porId('entrada-select');
    const botaoGps = porId('localizacao-botao');
    const botaoOrigemManual = porId('mapa-origem-manual');
    const avisoOrigem = porId('localizacao-aviso');
    const proximosForm = porId('mapa-proximos');
    const proximosResultado = porId('mapa-proximos-resultado');
    const modeloCartao = porId('mapa-cartao-local');
    const percurso = window.LocalizaPercurso;
    const grade = window.LocalizaGrade;
    const siglas = {
        predio: 'PR', banheiro: 'WC', auditorio: 'AU', sala: 'SA', laboratorio: 'LB', biblioteca: 'BI',
        restaurante: 'AL', entrada: 'EN', elevador: '♿', rampa: '♿', escada: 'ES', outro: '•',
        origem: 'O', destino: 'D', gps: 'EU',
    };
    const locais = new Map();
    const marcadores = new Map();
    const origens = new Map(config.entradas.filter((local) => local.no_mapa).map((local) => [local.id, local]));
    let mapa, camadaCampus, camadaTracado, camadaPinos, camadaGps, pontoGps, circuloGps, pinFoco, chegadaExterna;
    let origem, destino, gps, observacaoGps, consultaRota, consultaProximos, consultaFiltros, consultaSugestoes;
    let esperaSugestoes, escolhendoOrigem = false, usandoGps = false, centralizarGps = false;
    let rotaGoogle = false, googleDesenhado = false, falhaTiles = false, visualizacao = 'campus';

    function lembrar(lista) {
        for (const local of lista) locais.set(local.id, local);
    }

    function icone(tipo, x = 0, y = 0) {
        return L.divIcon({
            className: 'mapa-marcador mapa-marcador--' + tipo,
            html: '<span class="mapa-pin" aria-hidden="true"><span>' + siglas[tipo] + '</span></span>',
            iconSize: [30, 36], iconAnchor: [15 - x, 36 - y], popupAnchor: [x, y - 32],
        });
    }

    function visao(modo) {
        visualizacao = modo;
        elemento.hidden = modo !== 'campus' || !mapa;
        estatico.hidden = modo !== 'campus' || Boolean(mapa);
        avisoTiles.hidden = modo !== 'campus' || !falhaTiles;
        googleMapa.hidden = modo !== 'google' || !googleDesenhado;
        avisoGoogle.hidden = !avisoGoogle.textContent;
        rotaResultado.hidden = modo === 'campus' && rotaGoogle;
        if (mapa && modo === 'campus') mapa.invalidateSize();
    }

    function mostrarPlantas(etapa, rolar = true) {
        porId('mapa-planta-titulo').textContent = etapa.erro ? 'Andar do destino' : 'Percurso por andar';
        porId('mapa-planta-trecho').textContent = etapa.origem + ' → ' + etapa.destino;
        window.LocalizaPlantas.renderizar(porId('mapa-planta-conteudo'), etapa.andares);
        painelPlantas.hidden = false;
        if (rolar) painelPlantas.scrollIntoView({block: 'nearest'});
    }
    porId('mapa-ocultar-planta').addEventListener('click', () => {
        painelPlantas.hidden = true;
    });

    function criarCartao(lista, selecionado = lista[0]) {
        const cartao = modeloCartao.content.firstElementChild.cloneNode(true);
        const seletor = cartao.querySelector('select');
        const foto = cartao.querySelector('[data-foto]');
        const descricao = cartao.querySelector('[data-descricao]');
        const link = cartao.querySelector('[data-ver-local]');
        const botaoDestino = cartao.querySelector('[data-usar-destino]');
        let atual = selecionado;

        function mostrar(local) {
            atual = local;
            cartao.querySelector('[data-nome]').textContent = local.nome;
            const selecionado = local.id === destino?.id;
            const chegadaAproximada = selecionado && local.aproximada && chegadaExterna;
            const referencia = cartao.querySelector('[data-referencia]');
            referencia.hidden = !(chegadaAproximada || (local.aproximada && local.no_mapa && local.pin !== 'predio'));
            if (chegadaAproximada) referencia.textContent = 'O pin indica a chegada do trecho externo.';
            botaoDestino.hidden = selecionado;
            for (const campo of ['tipo', 'codigo', 'predio', 'andar', 'acesso']) {
                const no = cartao.querySelector('[data-' + campo + ']');
                let valor = local[campo];
                if (campo === 'acesso' && local.acessivel != null) {
                    valor = local.acessivel ? 'Verificada' : 'Sem confirmação cadastrada';
                }
                no.textContent = valor || '';
                no.parentElement.hidden = !valor;
            }
            foto.hidden = !local.foto;
            if (local.foto) {
                foto.src = local.foto;
                foto.alt = 'Foto de ' + local.nome;
            } else {
                foto.removeAttribute('src');
            }
            descricao.hidden = !local.descricao;
            descricao.textContent = local.descricao;
            link.hidden = !local.url;
            if (local.url) link.href = local.url;
        }
        if (lista.length > 1) {
            for (const local of lista) seletor.add(new Option([local.nome, local.andar].filter(Boolean).join(' · '), local.id));
            seletor.closest('label').hidden = false;
            seletor.value = atual.id;
            seletor.addEventListener('change', () => mostrar(lista[seletor.selectedIndex]));
        }
        cartao.querySelector('[data-usar-origem]').addEventListener('click', () => {
            mapa?.closePopup();
            definirOrigem(atual);
        });
        botaoDestino.addEventListener('click', () => {
            mapa?.closePopup();
            definirDestino(atual);
        });
        mostrar(atual);
        return cartao;
    }

    function focarLocal(local) {
        if (!local) return;
        cartaoAvulso.hidden = true;
        if (pinFoco) {
            camadaCampus.removeLayer(pinFoco);
            pinFoco = null;
        }
        if (!destino && mapa && local.coordenadas && visualizacao === 'campus') {
            mapa.setView(local.coordenadas, Math.max(18, mapa.getZoom()));
            const grupo = marcadores.get(local.id);
            if (grupo) {
                grupo.pin.setPopupContent(criarCartao(grupo.locais, local)).openPopup();
            } else {
                pinFoco = L.marker(local.coordenadas, {icon: icone(local.pin), title: local.nome, zIndexOffset: 1100})
                    .bindPopup(criarCartao([local]), {maxWidth: 290})
                    .addTo(camadaCampus)
                    .openPopup();
            }
            elemento.scrollIntoView({block: 'nearest'});
        } else {
            cartaoAvulso.replaceChildren(criarCartao([local]));
            cartaoAvulso.hidden = false;
            cartaoAvulso.scrollIntoView({block: 'nearest'});
        }
    }

    function renderizarMarcadores(predios) {
        pinFoco = null;
        marcadores.clear();
        camadaCampus?.clearLayers();
        const porCoordenada = new Map();
        for (const predio of predios) {
            lembrar(predio.locais);
            for (const local of predio.locais) {
                const chave = local.coordenadas.join(',');
                if (!porCoordenada.has(chave)) porCoordenada.set(chave, new Map());
                const porTipo = porCoordenada.get(chave);
                if (!porTipo.has(local.pin)) porTipo.set(local.pin, []);
                porTipo.get(local.pin).push(local);
            }
        }
        if (!mapa) return;
        for (const porTipo of porCoordenada.values()) {
            Array.from(porTipo).forEach(([tipo, itens], indice) => {
                const colunas = Math.min(3, porTipo.size - Math.floor(indice / 3) * 3);
                const x = ((indice % 3) - (colunas - 1) / 2) * 32;
                const y = Math.floor(indice / 3) * 34;
                const nome = itens.length === 1 ? itens[0].nome : itens[0].tipo + ' · ' + (itens[0].predio || itens[0].nome);
                const pin = L.marker(itens[0].coordenadas, {icon: icone(tipo, x, y), title: nome, alt: nome})
                    .bindPopup(() => criarCartao(itens), {maxWidth: 290})
                    .addTo(camadaCampus);
                pin.on('popupopen popupclose', (evento) => {
                    const aberto = evento.type === 'popupopen';
                    pin.getElement()?.classList.toggle('mapa-marcador--ativo', aberto);
                    pin.setZIndexOffset(aberto ? 1000 : 0);
                    if (!aberto) pin.setPopupContent(() => criarCartao(itens));
                });
                const grupo = {pin, locais: itens};
                for (const local of itens) marcadores.set(local.id, grupo);
            });
        }
    }

    function coordenadasDoDestino() {
        if (destino?.aproximada && chegadaExterna) return chegadaExterna;
        return destino?.coordenadas;
    }

    function reexibirSelecao() {
        if (!mapa) return;
        if (destino) camadaCampus.remove();
        else camadaCampus.addTo(mapa);
        if (destino && origem?.id !== 'gps') camadaGps.remove();
        else camadaGps.addTo(mapa);
        if (destino && pinFoco) {
            camadaCampus.removeLayer(pinFoco);
            pinFoco = null;
        }
        camadaPinos.clearLayers();
        const fim = coordenadasDoDestino();
        const sobrepostos = fim && origem?.coordenadas?.join(',') === fim.join(',');
        for (const [tipo, local, coordenadas] of [
            ['origem', origem, origem?.coordenadas], ['destino', destino, fim],
        ]) {
            if (!coordenadas || local.id === 'gps') continue;
            const ehDestino = tipo === 'destino';
            let rotulo = (ehDestino ? 'Destino · ' : 'Origem · ') + local.nome;
            if (local.aproximada) {
                rotulo += ehDestino && chegadaExterna ? ' (chegada do trecho externo)' : ' (referência aproximada)';
            }
            const texto = document.createElement('span');
            texto.textContent = rotulo;
            const deslocamento = sobrepostos ? (ehDestino ? 15 : -15) : 0;
            const pin = L.marker(coordenadas, {icon: icone(tipo, deslocamento), title: rotulo, zIndexOffset: 1200})
                .bindTooltip(texto)
                .addTo(camadaPinos);
            pin.getElement()?.setAttribute('aria-label', rotulo);
            if (ehDestino) pin.bindPopup(() => criarCartao([local]), {maxWidth: 290});
        }
    }

    function atualizarControles() {
        porId('mapa-calcular').disabled = !(origem && destino);
        porId('mapa-proximos-botao').disabled = !origem;
        porId('mapa-limpar-rota').hidden = !destino;
        porId('mapa-google-nota').hidden = !config.googleAtivo || acessivel.checked;
    }

    function definirOrigem(local, centralizar = true) {
        origem = local;
        usandoGps = local?.id === 'gps';
        if (!usandoGps) centralizarGps = false;
        consultaProximos?.abort();
        proximosResultado.replaceChildren();
        if (origem) {
            if (![...seletorOrigem.options].some((opcao) => opcao.value === origem.id)) {
                seletorOrigem.add(new Option(origem.nome, origem.id));
            }
            origens.set(origem.id, origem);
            avisoOrigem.textContent = 'Origem · ' + origem.nome + (origem.aproximada ? ' (referência aproximada)' : '');
            if (usandoGps && Number.isFinite(origem.precisao)) {
                avisoOrigem.textContent += ' (precisão aproximada de ' + Math.round(origem.precisao) + ' m)';
            }
        } else {
            avisoOrigem.textContent = '';
        }
        seletorOrigem.value = local?.id ?? '';
        grade?.guardarSelecao(origem, acessivel.checked);
        atualizarControles();
        if (destino) {
            calcularRota();
        } else {
            reexibirSelecao();
            if (centralizar && mapa && local?.coordenadas) mapa.setView(local.coordenadas, 17);
        }
    }

    function definirDestino(local, calcular = true) {
        destino = local;
        const rotulo = [local.nome, local.predio, local.andar].filter(Boolean).join(' · ');
        porId('mapa-destino-nome').textContent = rotulo;
        cartaoAvulso.hidden = true;
        atualizarControles();
        if (calcular) {
            atualizarEndereco();
            calcularRota();
        } else {
            limparVisualizacaoDaRota();
        }
        if (mapa && local.coordenadas) mapa.setView(local.coordenadas, 18);
        if (calcular && !origem) {
            seletorOrigem.focus({preventScroll: true});
            porId('mapa-navegacao').scrollIntoView({block: 'nearest'});
        } else if (calcular && mapa) {
            elemento.scrollIntoView({block: 'nearest'});
        }
    }

    function atualizarEndereco(endereco = location.href) {
        const url = new URL(endereco, location.href);
        if (destino) url.searchParams.set('destino', destino.id);
        else url.searchParams.delete('destino');
        history.replaceState(null, '', url);
    }

    function dadosDaOrigem() {
        const dados = new FormData(rotaForm);
        dados.set('origem', origem.id);
        if (origem.id === 'gps' || origem.id === 'mapa') {
            dados.set('origem_latitude', origem.coordenadas[0]);
            dados.set('origem_longitude', origem.coordenadas[1]);
        }
        return dados;
    }

    function limparVisualizacaoDaRota() {
        consultaRota?.abort();
        chegadaExterna = null;
        rotaGoogle = false;
        googleDesenhado = false;
        avisoGoogle.textContent = '';
        googleMapa.replaceChildren();
        camadaTracado?.clearLayers();
        rotaResultado.replaceChildren();
        painelPlantas.hidden = true;
        porId('mapa-planta-conteudo').replaceChildren();
        visao('campus');
        reexibirSelecao();
    }

    function desenharCampus(etapa) {
        if (!mapa || etapa.caminho.length < 2) return;
        const linha = L.polyline(etapa.caminho, {color: percurso.corExterna, weight: 6}).addTo(camadaTracado);
        const limites = linha.getBounds();
        const posicao = coordenadasDoDestino();
        if (posicao) limites.extend(posicao);
        if (origem?.coordenadas) limites.extend(origem.coordenadas);
        mapa.fitBounds(limites, {padding: [32, 32], maxZoom: 18});
    }

    async function exibirGoogle(etapa, consulta) {
        function mostrarCampus(mensagem) {
            rotaGoogle = false;
            googleDesenhado = false;
            avisoGoogle.textContent = mensagem;
            visao('campus');
        }
        rotaGoogle = true;
        visao('google');
        if (!config.googleKey || etapa.caminho.length < 2) {
            mostrarCampus('As instruções do Google Maps estão disponíveis no painel da rota.');
            return;
        }
        avisoGoogle.textContent = 'Carregando o mapa do percurso a pé…';
        visao('google');
        try {
            window.gm_authFailure = () => {
                if (consulta.signal.aborted) return;
                mostrarCampus('Mapa do Google indisponível. Consulte as instruções da rota.');
            };
            const api = await percurso.carregarGoogle(config.googleKey);
            if (consulta.signal.aborted || !rotaGoogle) return;
            googleMapa.hidden = false;
            const fim = destino.aproximada ? etapa.caminho.at(-1) : coordenadasDoDestino();
            percurso.desenharGoogle(api, googleMapa, etapa.caminho, fim, origem);
            googleDesenhado = true;
            avisoGoogle.textContent = '';
        } catch {
            if (consulta.signal.aborted) return;
            mostrarCampus('Mapa do Google indisponível. Consulte as instruções da rota.');
            return;
        }
        if (visualizacao === 'google') visao('google');
        else googleMapa.hidden = true;
    }

    async function calcularRota() {
        limparVisualizacaoDaRota();
        rotaAviso.textContent = '';
        if (!destino) return;
        if (!origem) {
            rotaAviso.textContent = 'Selecione uma origem para calcular a rota.';
            return;
        }
        const consulta = new AbortController();
        consultaRota = consulta;
        const dados = dadosDaOrigem();
        dados.set('destino', destino.id);
        rotaAviso.textContent = 'Calculando rota…';
        try {
            const resposta = await fetch(portal.dataset.roteiroUrl, {method: 'POST', body: dados, signal: consulta.signal});
            const plano = await resposta.json();
            if (consulta.signal.aborted) return;
            if (!resposta.ok) throw new Error(plano.erro);
            const avisos = {
                ok: acessivel.checked ? 'Rota acessível calculada.' : 'Rota calculada.',
                parcial: 'Rota parcial. Confira os trechos disponíveis.',
                indisponivel: acessivel.checked ? 'Não há rota acessível verificada para esta seleção.' : 'Não foi possível completar esta rota.',
            };
            rotaAviso.textContent = avisos[plano.estado];
            grade?.informarRota(destino.id, plano);
            percurso.apresentar(rotaResultado, plano, mostrarPlantas, (id) => {
                const entrada = origens.get(id);
                if (entrada) definirOrigem(entrada);
            });
            const externa = plano.etapas.find((etapa) => etapa.tipo === 'externo' && etapa.caminho);
            chegadaExterna = externa?.provedor !== 'google' ? externa?.caminho.at(-1) : null;
            reexibirSelecao();
            if (externa?.provedor === 'google') exibirGoogle(externa, consulta);
            else if (externa) desenharCampus(externa);
            const interna = plano.etapas.find((etapa) => (
                ['entrada', 'interno'].includes(etapa.tipo) && etapa.andares?.length
            ));
            if (interna) mostrarPlantas(interna, false);
        } catch {
            if (!consulta.signal.aborted) rotaAviso.textContent = 'A rota não pôde ser calculada agora. Confira a origem e o destino e tente novamente.';
        }
    }

    rotaForm.addEventListener('submit', (evento) => {
        evento.preventDefault();
        calcularRota();
    });
    porId('mapa-limpar-rota').addEventListener('click', () => {
        destino = null;
        rotaAviso.textContent = '';
        porId('mapa-destino-nome').textContent = 'Escolha um destino na busca ou no mapa.';
        atualizarEndereco();
        limparVisualizacaoDaRota();
        cartaoAvulso.hidden = true;
        atualizarControles();
    });
    acessivel.addEventListener('change', () => {
        grade?.guardarSelecao(origem, acessivel.checked);
        atualizarControles();
        if (origem && destino) calcularRota();
    });

    seletorOrigem.addEventListener('change', () => definirOrigem(origens.get(seletorOrigem.value)));
    botaoOrigemManual.addEventListener('click', () => {
        escolhendoOrigem = !escolhendoOrigem;
        elemento.classList.toggle('marcando-origem', escolhendoOrigem);
        botaoOrigemManual.setAttribute('aria-pressed', String(escolhendoOrigem));
        avisoOrigem.textContent = escolhendoOrigem
            ? 'Clique ou toque no ponto de partida no mapa.'
            : origem ? 'Origem · ' + origem.nome : '';
        visao(escolhendoOrigem || !rotaGoogle ? 'campus' : 'google');
        if (escolhendoOrigem) elemento.scrollIntoView({block: 'nearest'});
    });

    function desenharGps() {
        if (!mapa) return;
        if (!pontoGps) {
            pontoGps = L.marker(gps.coordenadas, {icon: icone('gps'), title: gps.nome, zIndexOffset: 1300})
                .bindTooltip(gps.nome).addTo(camadaGps);
            circuloGps = L.circle(gps.coordenadas, {color: '#1f71b9', weight: 1, fillOpacity: 0.15, interactive: false})
                .addTo(camadaGps);
        }
        pontoGps.setLatLng(gps.coordenadas);
        circuloGps.setLatLng(gps.coordenadas).setRadius(gps.precisao);
        if (!destino && centralizarGps && visualizacao === 'campus') mapa.setView(gps.coordenadas, 17);
    }

    function atualizarGps(coords) {
        gps = {
            id: 'gps', nome: 'Minha localização', coordenadas: [coords.latitude, coords.longitude],
            precisao: coords.accuracy, instante: Date.now(),
        };
        origens.set('gps', gps);
        desenharGps();
        centralizarGps = false;
        if (!usandoGps) return;
        const moveu = origem?.id !== 'gps' || (mapa
            ? L.latLng(origem.coordenadas).distanceTo(gps.coordenadas) >= 25
            : origem.coordenadas.join(',') !== gps.coordenadas.join(','));
        if (moveu) definirOrigem(gps, false);
        avisoOrigem.textContent = 'Origem · Minha localização (precisão aproximada de ' + Math.round(coords.accuracy) + ' m)';
    }

    if (navigator.geolocation) {
        botaoGps.hidden = false;
        botaoGps.addEventListener('click', () => {
            usandoGps = true;
            centralizarGps = true;
            if (gps) {
                definirOrigem(gps);
            } else {
                avisoOrigem.textContent = 'Buscando sua localização…';
            }
            if (observacaoGps != null) return;
            observacaoGps = navigator.geolocation.watchPosition(
                ({coords}) => atualizarGps(coords),
                (erro) => {
                    if (erro.code === 1) {
                        navigator.geolocation.clearWatch(observacaoGps);
                        observacaoGps = null;
                    }
                    if (usandoGps) avisoOrigem.textContent = 'Localização indisponível. Escolha uma origem manualmente.';
                },
                {enableHighAccuracy: true, timeout: 10000, maximumAge: 30000},
            );
        });
    }

    proximosForm.addEventListener('submit', async (evento) => {
        evento.preventDefault();
        if (!origem) return;
        consultaProximos?.abort();
        const consulta = new AbortController();
        consultaProximos = consulta;
        const dados = dadosDaOrigem();
        dados.set('categoria', proximosForm.elements.categoria.value);
        proximosResultado.textContent = 'Buscando locais…';
        try {
            const resposta = await fetch(portal.dataset.proximosUrl, {method: 'POST', body: dados, signal: consulta.signal});
            const resultado = await resposta.json();
            if (consulta.signal.aborted) return;
            if (!resposta.ok) throw new Error(resultado.erro);
            if (resultado.estado !== 'ok') {
                proximosResultado.textContent = resultado.erro;
                return;
            }
            const local = resultado.local;
            const resumo = document.createElement('p');
            resumo.textContent = [local.nome, local.detalhe, percurso.medidas(resultado.distancia_m, resultado.duracao_segundos)].filter(Boolean).join(' · ');
            if (!resultado.por_percurso) resumo.textContent += ' em linha reta entre referências cadastradas.';
            const mostrar = document.createElement('button');
            mostrar.type = 'button';
            mostrar.className = 'botao botao-secundario';
            mostrar.textContent = 'Ver local';
            mostrar.addEventListener('click', () => focarLocal(local));
            const navegar = document.createElement('button');
            navegar.type = 'button';
            navegar.className = 'botao';
            navegar.textContent = 'Traçar rota';
            navegar.addEventListener('click', () => {
                if (resultado.acessivel) {
                    acessivel.checked = true;
                    grade?.guardarSelecao(origem, true);
                }
                definirDestino(local);
            });
            const acoes = document.createElement('div');
            acoes.className = 'mapa-acoes';
            acoes.append(mostrar, navegar);
            proximosResultado.replaceChildren(resumo, acoes);
        } catch {
            if (!consulta.signal.aborted) proximosResultado.textContent = 'A busca por locais próximos está indisponível.';
        }
    });

    function prepararResultados() {
        for (const acoes of resultados.querySelectorAll('[data-acoes-local]')) acoes.hidden = false;
    }

    function esconderSugestoes() {
        clearTimeout(esperaSugestoes);
        consultaSugestoes?.abort();
        sugestoes.hidden = true;
        sugestoes.replaceChildren();
    }

    async function buscarResultados(url) {
        esconderSugestoes();
        consultaFiltros?.abort();
        const consulta = new AbortController();
        consultaFiltros = consulta;
        try {
            const resposta = await fetch(url, {headers: {Accept: 'application/json'}, signal: consulta.signal});
            if (!resposta.ok) throw new Error('Busca indisponível');
            const dados = await resposta.json();
            if (consulta.signal.aborted) return;
            lembrar(dados.locais);
            renderizarMarcadores(dados.predios);
            resultados.innerHTML = dados.html;
            prepararResultados();
            atualizarEndereco(url);
        } catch {
            if (!consulta.signal.aborted) {
                const erro = document.createElement('p');
                erro.textContent = 'Não foi possível atualizar os resultados. Tente buscar novamente.';
                resultados.replaceChildren(erro);
            }
        }
    }

    function urlFiltros() {
        const url = new URL(filtro.action);
        url.search = new URLSearchParams(new FormData(filtro));
        if (destino) url.searchParams.set('destino', destino.id);
        return url;
    }

    function filtrarAndares() {
        const predio = filtro.elements.predio.value;
        const seletor = filtro.elements.andar;
        for (const opcao of seletor.options) {
            opcao.hidden = Boolean(predio && opcao.value && opcao.dataset.predio !== predio);
        }
        if (seletor.selectedOptions[0]?.hidden) seletor.value = '';
    }

    filtro.addEventListener('submit', (evento) => {
        evento.preventDefault();
        buscarResultados(urlFiltros());
    });
    for (const nome of ['categoria', 'predio', 'andar']) {
        filtro.elements[nome].addEventListener('change', () => {
            filtrarAndares();
            buscarResultados(urlFiltros());
        });
    }
    porId('mapa-limpar-filtros').addEventListener('click', (evento) => {
        evento.preventDefault();
        filtro.reset();
        busca.value = '';
        filtro.elements.categoria.value = 'todos';
        filtro.elements.predio.value = '';
        filtro.elements.andar.value = '';
        filtrarAndares();
        buscarResultados(urlFiltros());
    });
    resultados.addEventListener('click', (evento) => {
        const botao = evento.target.closest('[data-selecionar-destino], [data-selecionar-origem]');
        if (botao) {
            if (evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.altKey) return;
            const {selecionarDestino, selecionarOrigem} = botao.dataset;
            const local = locais.get(selecionarDestino || selecionarOrigem);
            if (!local) return;
            evento.preventDefault();
            if (selecionarDestino) definirDestino(local);
            else definirOrigem(local);
            return;
        }
        const pagina = evento.target.closest('.mapa-paginacao a');
        if (pagina && !evento.ctrlKey && !evento.metaKey && !evento.shiftKey && !evento.altKey) {
            evento.preventDefault();
            buscarResultados(pagina.href);
        }
    });

    portal.addEventListener('click', (evento) => {
        const link = evento.target.closest('[data-ir-para-sala]');
        if (!link || evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.altKey) return;
        const sala = locais.get(link.dataset.irParaSala);
        if (!sala) return;
        evento.preventDefault();
        definirDestino(sala);
    });

    busca.addEventListener('input', () => {
        esconderSugestoes();
        if (busca.value.trim().length < 2) return;
        esperaSugestoes = setTimeout(async () => {
            const consulta = new AbortController();
            consultaSugestoes = consulta;
            const url = new URL(filtro.dataset.sugestoesUrl, window.location.href);
            url.search = new URLSearchParams(new FormData(filtro));
            url.searchParams.set('q', busca.value.trim());
            try {
                const resposta = await fetch(url, {signal: consulta.signal});
                if (!resposta.ok) return;
                const dados = await resposta.json();
                if (consulta.signal.aborted) return;
                for (const local of dados.sugestoes) {
                    const li = document.createElement('li');
                    const botao = document.createElement('button');
                    const subtitulo = document.createElement('small');
                    botao.type = 'button';
                    botao.textContent = local.nome;
                    subtitulo.textContent = local.detalhe || local.tipo;
                    botao.append(subtitulo);
                    botao.addEventListener('click', () => {
                        busca.value = local.codigo || local.nome;
                        esconderSugestoes();
                        if (local.destino) definirDestino(local);
                        else buscarResultados(urlFiltros());
                    });
                    li.append(botao);
                    sugestoes.append(li);
                }
                sugestoes.hidden = !dados.sugestoes.length;
            } catch {
                if (!consulta.signal.aborted) esconderSugestoes();
            }
        }, 180);
    });
    filtro.addEventListener('keydown', (evento) => {
        if (evento.key === 'Escape') esconderSugestoes();
    });

    if (window.L) {
        elemento.hidden = false;
        mapa = L.map(elemento, {scrollWheelZoom: false}).setView([-22.9793, -43.23245], 17);
        camadaCampus = L.layerGroup().addTo(mapa);
        camadaTracado = L.layerGroup().addTo(mapa);
        camadaPinos = L.layerGroup().addTo(mapa);
        camadaGps = L.layerGroup().addTo(mapa);
        const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            referrerPolicy: 'strict-origin-when-cross-origin',
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        });
        let carregouTile = false;
        tiles.on('tileload', () => {
            carregouTile = true;
            falhaTiles = false;
            avisoTiles.hidden = true;
        });
        tiles.on('tileerror', () => {
            if (carregouTile) return;
            falhaTiles = true;
            avisoTiles.hidden = visualizacao !== 'campus';
        });
        tiles.addTo(mapa);
        botaoOrigemManual.hidden = false;
        mapa.on('click', ({latlng}) => {
            if (!escolhendoOrigem) return;
            escolhendoOrigem = false;
            elemento.classList.remove('marcando-origem');
            botaoOrigemManual.setAttribute('aria-pressed', 'false');
            definirOrigem({id: 'mapa', nome: 'Ponto marcado no mapa', coordenadas: [latlng.lat, latlng.lng]}, false);
        });
    }
    porId('mapa-navegacao').hidden = false;
    lembrar(JSON.parse(porId('mapa-lista').textContent));
    renderizarMarcadores(JSON.parse(porId('mapa-dados').textContent));
    prepararResultados();
    filtrarAndares();
    visao('campus');
    const anterior = grade?.selecao();
    acessivel.checked = Boolean(anterior?.acessivel);
    if (anterior?.origem?.id === 'gps') {
        gps = anterior.origem;
        desenharGps();
    }
    const origemAnterior = anterior?.origem;
    definirOrigem(origens.get(origemAnterior?.id) || locais.get(origemAnterior?.id) || origemAnterior || null, false);
    if (config.destino) {
        definirDestino(config.destino, false);
        calcularRota();
        if (location.hash === '#mapa-navegacao') {
            porId('mapa-navegacao').scrollIntoView({block: 'nearest'});
            if (!origem) seletorOrigem.focus({preventScroll: true});
        }
    }
})();
