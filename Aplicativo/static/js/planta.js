(() => {
    const tipos = {origem: 'Origem', destino: 'Destino', transicao: 'Mudança de andar'};

    function elemento(tag, texto, classe) {
        const no = document.createElement(tag);
        if (texto) no.textContent = texto;
        if (classe) no.className = classe;
        return no;
    }

    function desenhar(andar, figura, imagem, aviso) {
        const largura = imagem.naturalWidth;
        const altura = imagem.naturalHeight;
        const dentro = (posicao) => posicao && posicao[0] <= largura && posicao[1] <= altura;
        const linhas = andar.linhas.filter((linha) => linha.every(dentro));
        if (linhas.length) {
            const escala = Math.min(1, 1400 / Math.max(largura, altura));
            const canvas = elemento('canvas');
            canvas.width = Math.ceil(largura * escala);
            canvas.height = Math.ceil(altura * escala);
            canvas.setAttribute('aria-hidden', 'true');
            const desenho = canvas.getContext('2d');
            desenho.strokeStyle = getComputedStyle(figura).getPropertyValue('--verde-puc').trim();
            desenho.lineWidth = Math.max(3, canvas.width * 0.006);
            desenho.lineCap = 'round';
            desenho.beginPath();
            for (const [[x, y], [fimX, fimY]] of linhas) {
                desenho.moveTo(x * escala, y * escala);
                desenho.lineTo(fimX * escala, fimY * escala);
            }
            desenho.stroke();
            figura.append(canvas);
        }
        for (const local of andar.marcadores) {
            if (!dentro(local.posicao)) continue;
            const ponto = elemento('span', '', 'planta-marcador planta-marcador--' + local.tipo);
            ponto.style.left = (100 * local.posicao[0] / largura) + '%';
            ponto.style.top = (100 * local.posicao[1] / altura) + '%';
            ponto.title = local.nome;
            ponto.setAttribute('aria-hidden', 'true');
            figura.append(ponto);
        }
        if (linhas.length < andar.linhas.length || andar.marcadores.some((local) => tipos[local.tipo] && !dentro(local.posicao))) {
            aviso.textContent = 'Alguns pontos do percurso ainda não têm posição cadastrada na planta.';
        }
    }

    function renderizar(container, andares) {
        const conteudo = elemento('div');
        container.replaceChildren();
        if (!andares.length) return;
        if (andares.length > 1) {
            const label = elemento('label', 'Andar do percurso');
            const seletor = elemento('select', '', 'campo');
            for (const [indice, andar] of andares.entries()) {
                seletor.add(new Option(andar.nome, String(indice)));
            }
            seletor.addEventListener('change', () => mostrarAndar(andares[seletor.selectedIndex]));
            label.append(seletor);
            container.append(label);
        }
        container.append(conteudo);

        function mostrarAndar(andar) {
            conteudo.replaceChildren();
            const aviso = elemento('p', '', 'planta-nota');
            aviso.setAttribute('role', 'status');
            if (andar.referencia) {
                const link = elemento('a', andar.titulo_referencia);
                link.href = andar.referencia;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                conteudo.append(link);
            }
            if (andar.imagem) {
                const figura = elemento('figure', '', 'planta-figura');
                const imagem = elemento('img');
                imagem.alt = 'Planta de ' + andar.nome;
                if (!andar.somente_referencia) {
                    imagem.addEventListener('load', () => desenhar(andar, figura, imagem, aviso));
                }
                imagem.addEventListener('error', () => {
                    figura.remove();
                    aviso.textContent = 'A imagem da planta está indisponível.';
                });
                figura.append(imagem);
                conteudo.append(figura);
                imagem.src = andar.imagem;
            } else if (!andar.referencia) {
                aviso.textContent = 'Planta indisponível para ' + andar.nome + '.';
            }
            conteudo.append(aviso);
            const rotulos = andar.marcadores.filter((local) => tipos[local.tipo]);
            if (rotulos.length) {
                const lista = elemento('ul', '', 'planta-rotulos');
                for (const local of rotulos) lista.append(elemento('li', tipos[local.tipo] + ' · ' + local.nome));
                conteudo.append(lista);
            }
        }
        mostrarAndar(andares[0]);
    }

    window.LocalizaPlantas = {renderizar};
    for (const container of document.querySelectorAll('[data-plantas]')) {
        const andares = document.getElementById(container.dataset.plantas);
        if (andares) renderizar(container, JSON.parse(andares.textContent));
    }
})();
