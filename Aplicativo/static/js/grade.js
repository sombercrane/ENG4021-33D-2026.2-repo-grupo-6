(() => {
    const painel = document.querySelector('[data-grade-painel]');
    if (!painel) return;

    const conteudo = painel.querySelector('[data-grade-conteudo]');
    const chave = 'localizaPuc.selecaoDoMapa';
    const validadeGps = 5 * 60 * 1000;
    let usuario = painel.dataset.usuario;
    let selecao = lerSelecao();
    let estimativas = {}, rotaEscolhida, consulta, espera, htmlAtual, ajusteRelogio = 0;

    function lerSelecao() {
        try {
            const anterior = JSON.parse(sessionStorage.getItem(chave));
            if (anterior && anterior.usuario === usuario) {
                const origem = anterior.origem;
                const gpsVencido = origem?.id === 'gps' && !(Date.now() - origem.instante < validadeGps);
                return {origem: gpsVencido ? null : origem, acessivel: anterior.acessivel};
            }
        } catch {
            // O navegador pode restringir o armazenamento da sessão.
        }
        return {origem: null, acessivel: false};
    }

    function guardarSelecao(origem, acessivel) {
        if (origem === selecao.origem && acessivel === selecao.acessivel) return;
        selecao = {origem, acessivel};
        try {
            sessionStorage.setItem(chave, JSON.stringify({usuario, ...selecao}));
        } catch {
            // A seleção continua disponível enquanto a página estiver aberta.
        }
        estimativas = {};
        rotaEscolhida = null;
        consulta?.abort();
        apresentarEstimativas();
        agendarAtualizacao();
    }

    function apresentarEstimativas() {
        const {origem, acessivel} = selecao;
        const nota = conteudo.querySelector('[data-grade-origem]');
        if (nota) {
            nota.hidden = false;
            nota.textContent = origem
                ? 'Origem da caminhada · ' + origem.nome + (acessivel ? ' · Modo acessível' : '')
                : 'Escolha uma origem no mapa para estimar a caminhada.';
        }
        const agora = Date.now() + ajusteRelogio;
        for (const aula of conteudo.querySelectorAll('[data-destino-aula]')) {
            const destino = aula.dataset.destinoAula;
            const plano = rotaEscolhida?.destino === destino ? rotaEscolhida.plano : estimativas[destino];
            const indicador = aula.querySelector('[data-estimativa-aula]');
            indicador.hidden = !origem;
            if (!origem) continue;
            const segundos = plano?.cobertura?.duracao_segundos;
            if (segundos == null) {
                indicador.textContent = acessivel
                    ? 'Sem caminhada acessível verificada a partir desta origem.'
                    : 'Sem estimativa de caminhada a partir desta origem.';
                continue;
            }
            const tempo = segundos > 0 && segundos < 60 ? 'menos de 1 min' : Math.ceil(segundos / 60) + ' min';
            const parcial = plano.estado === 'parcial';
            let texto = parcial
                ? `Trechos cobertos em ${tempo}. Rota parcial sem previsão de chegada à sala.`
                : `Caminhada estimada em ${tempo}.`;
            const inicio = Date.parse(aula.dataset.inicioAula);
            if (agora < inicio && agora + segundos * 1000 > inicio) {
                texto += parcial
                    ? ' Os trechos calculados já ultrapassam o início da aula.'
                    : ' A chegada estimada é após o início da aula.';
            }
            indicador.textContent = texto;
        }
    }

    function informarRota(destino, plano) {
        rotaEscolhida = {destino, plano};
        apresentarEstimativas();
    }

    function agendarAtualizacao(apos = 0) {
        clearTimeout(espera);
        if (!document.hidden) espera = setTimeout(atualizar, apos);
    }

    async function atualizar() {
        if (document.hidden) return;
        consulta?.abort();
        const controle = new AbortController();
        consulta = controle;
        const opcoes = {cache: 'no-store', signal: controle.signal};
        const {origem, acessivel} = selecao;
        let envio = opcoes;
        if (usuario && origem) {
            const dados = new FormData();
            dados.set('csrfmiddlewaretoken', painel.dataset.csrf);
            dados.set('usuario', usuario);
            dados.set('origem', origem.id);
            if (acessivel) dados.set('acessivel', 'on');
            if (origem.id === 'gps' || origem.id === 'mapa') {
                dados.set('origem_latitude', origem.coordenadas[0]);
                dados.set('origem_longitude', origem.coordenadas[1]);
            }
            envio = {...opcoes, method: 'POST', body: dados};
        }

        try {
            let resposta = await fetch(painel.dataset.gradePainel, envio);
            if (envio.body && resposta.status === 403) resposta = await fetch(painel.dataset.gradePainel, opcoes);
            if (!resposta.ok) throw new Error('Agenda indisponível');
            const dados = resposta.status === 204 ? {usuario: '', html: '', estimativas: {}} : await resposta.json();
            if (controle.signal.aborted) return;
            if (usuario !== dados.usuario) {
                usuario = dados.usuario;
                selecao = lerSelecao();
                rotaEscolhida = null;
            }
            painel.dataset.csrf = dados.csrf || '';
            painel.hidden = !usuario;
            if (dados.agora) ajusteRelogio = Date.parse(dados.agora) - Date.now();

            if (dados.html !== htmlAtual) {
                const foco = conteudo.contains(document.activeElement) ? document.activeElement.href : null;
                conteudo.innerHTML = dados.html;
                htmlAtual = dados.html;
                if (foco) {
                    const link = Array.from(conteudo.querySelectorAll('a')).find((item) => item.href === foco);
                    link?.focus({preventScroll: true});
                }
            }
            estimativas = dados.estimativas;
            apresentarEstimativas();
            agendarAtualizacao(Math.max(250, dados.atualizar_em_ms ?? 60000));
        } catch {
            if (!controle.signal.aborted) agendarAtualizacao(60000);
        }
    }

    window.LocalizaGrade = {selecao: () => selecao, guardarSelecao, informarRota};
    document.addEventListener('visibilitychange', () => agendarAtualizacao());
    window.addEventListener('focus', () => agendarAtualizacao());
    window.addEventListener('pageshow', () => agendarAtualizacao());
    agendarAtualizacao();
})();
