from django import forms
from django.db.models import Q

from .models import AcessoExterno, Andar, Aula, Espaco, Ponto, Predio
from .roteiro import OrigemMapa, local_por_chave

CATEGORIAS = [
    ("todos", "Todos"),
    ("predio", "Prédios"),
    ("sala", "Salas"),
    ("laboratorio", "Laboratórios"),
    ("auditorio", "Auditórios"),
    ("banheiro", "Banheiros"),
    ("biblioteca", "Bibliotecas"),
    ("restaurante", "Alimentação"),
    ("entrada", "Entradas"),
    ("elevador", "Elevadores"),
    ("escada", "Escadas"),
    ("rampa", "Rampas"),
    ("outro", "Outros espaços"),
]

CATEGORIAS_PROXIMAS = (
    ("banheiro", "Banheiro"),
    ("banheiro-acessivel", "Banheiro acessível"),
    ("elevador", "Elevador"),
    ("entrada", "Entrada"),
    ("restaurante", "Alimentação"),
)


class PesquisaForm(forms.Form):
    busca = forms.CharField(
        required=False,
        max_length=150,
        label="Pesquisar",
        widget=forms.TextInput(attrs={
            "placeholder":
                "Nome ou código do local",
            "class": "campo-busca",
        }),
    )
    categoria = forms.ChoiceField(
        choices=CATEGORIAS,
        required=False,
        initial="todos",
    )

    def clean_busca(self):
        busca = self.cleaned_data["busca"]
        busca = busca.strip()
        return busca

    def clean_categoria(self):
        cat = self.cleaned_data["categoria"]
        return cat or "todos"


class SeletorDeAndar(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        opcao = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value:
            opcao["attrs"]["data-predio"] = value.instance.predio_id
        return opcao


class PesquisaMapaForm(PesquisaForm):
    """Formulario da tela do mapa: busca e categoria (herdados de
    PesquisaForm) mais prédio e andar, vindos do banco."""

    predio = forms.ModelChoiceField(
        queryset=Predio.objects.none(),
        required=False,
        empty_label="Todos os prédios",
        label="Prédio",
    )
    andar = forms.ModelChoiceField(
        queryset=Andar.objects.none(),
        required=False,
        empty_label="Todos os andares",
        label="Andar",
        widget=SeletorDeAndar,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["busca"].widget.attrs["class"] = "campo"
        for nome in ("categoria", "predio", "andar"):
            self.fields[nome].widget.attrs["class"] = "campo"

        self.fields["predio"].queryset = Predio.objects.order_by("nome")
        self.fields["predio"].label_from_instance = lambda p: p.nome
        self.fields["andar"].label_from_instance = (
            lambda a: f"{a.predio.nome} — {a.nome}"
        )
        self.fields["andar"].queryset = (
            Andar.objects.select_related("predio")
            .order_by("predio__nome", "numero")
        )

    def clean(self):
        dados = super().clean()
        predio = dados.get("predio")
        andar = dados.get("andar")
        if predio and andar and andar.predio_id != predio.pk:
            self.add_error("andar", "Escolha um andar do prédio selecionado.")
        return dados


class AulaForm(forms.ModelForm):
    dias_semana = forms.TypedMultipleChoiceField(
        choices=Aula.DIAS_SEMANA,
        coerce=int,
        widget=forms.CheckboxSelectMultiple,
        label="Dias da semana",
    )

    class Meta:
        model = Aula
        fields = [
            "disciplina",
            "turma",
            "dias_semana",
            "dia_semana",
            "horario_inicio",
            "horario_fim",
            "sala",
            "codigo_sala",
        ]
        labels = {
            "disciplina": "Disciplina",
            "dia_semana": "Dia da semana",
            "horario_inicio": "Horário de início",
            "horario_fim": "Horário de término",
            "sala": "Sala ou espaço da aula",
        }
        widgets = {
            "horario_inicio": forms.TimeInput(
                format="%H:%M",
                attrs={
                    "type": "text",
                    "placeholder": "Ex.: 08:00",
                    "pattern": "([01][0-9]|2[0-3]):[0-5][0-9]",
                    "maxlength": "5",
                },
            ),
            "horario_fim": forms.TimeInput(
                format="%H:%M",
                attrs={
                    "type": "text",
                    "placeholder": "Ex.: 14:30",
                    "pattern": "([01][0-9]|2[0-3]):[0-5][0-9]",
                    "maxlength": "5",
                },
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk:
            self.fields.pop("dias_semana")
        else:
            self.fields.pop("dia_semana")

        if self.instance.sala_id:
            self.initial["codigo_sala"] = ""
        self.fields["codigo_sala"].help_text = "Preencha se a sala ainda estiver sem vínculo com o catálogo."

        for nome in ("horario_inicio", "horario_fim"):
            self.fields[nome].input_formats = ["%H:%M"]
            self.fields[nome].help_text = (
                "Use o formato de 24 horas: HH:MM."
            )

        for nome, campo in self.fields.items():
            if nome != "dias_semana":
                campo.widget.attrs["class"] = "campo"

        self.fields["sala"].queryset = (
            Espaco.objects.filter(Q(publicado=True) | Q(pk=self.instance.sala_id))
            .select_related("andar__predio", "tipo")
            .order_by("andar__predio__nome", "codigo", "nome")
        )
        self.fields["sala"].empty_label = "Selecione o espaço"
        self.fields["sala"].label_from_instance = (
            lambda e: (
                f"{e.codigo} — {e.nome} — "
                f"{e.andar.predio.sigla} / {e.andar.nome}"
            )
        )

    def clean(self):
        dados = super().clean()
        sala = dados.get("sala")
        if sala:
            dados["codigo_sala"] = sala.codigo.strip()
        return dados


class DestinoRotaForm(forms.Form):
    destino = forms.ChoiceField(label="Destino", widget=forms.Select(attrs={"class": "campo"}))
    acessivel = forms.BooleanField(label="Usar percurso interno acessível", required=False)

    def __init__(self, predio, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pontos = (
            Ponto.objects.filter(andar__predio=predio)
            .select_related("andar")
            .order_by("andar__numero", "nome", "pk")
        )
        espacos = (
            Espaco.objects.filter(andar__predio=predio, publicado=True)
            .select_related("andar", "ponto_acesso__andar")
            .order_by("andar__numero", "nome", "pk")
        )
        por_espaco = {f"espaco-{espaco.pk}": espaco for espaco in espacos}
        por_ponto = {f"ponto-{ponto.pk}": ponto for ponto in self.pontos}
        self.destinos = por_espaco | por_ponto
        self.fields["destino"].choices = [
            ("", "Escolha o destino"),
            ("Espaços", [(chave, self.rotulo_local(local)) for chave, local in por_espaco.items()]),
            ("Pontos de interesse", [(chave, self.rotulo_local(local)) for chave, local in por_ponto.items()]),
        ]

    @staticmethod
    def rotulo_local(local):
        nome = f"{local.codigo} · {local.nome}" if isinstance(local, Espaco) and local.codigo else local.nome
        return f"{nome} — {local.andar.nome}"

    def clean_destino(self):
        return self.destinos[self.cleaned_data["destino"]]


class RotaInternaForm(DestinoRotaForm):
    field_order = ("origem", "destino", "acessivel")
    origem = forms.ModelChoiceField(
        queryset=Ponto.objects.none(),
        label="Ponto de partida",
        empty_label="Escolha um ponto",
        widget=forms.Select(attrs={"class": "campo"}),
    )

    def __init__(self, predio, *args, **kwargs):
        super().__init__(predio, *args, **kwargs)
        self.fields["origem"].queryset = self.pontos
        self.fields["origem"].label_from_instance = self.rotulo_local


class RotaExternaForm(DestinoRotaForm):
    field_order = ("chegada", "destino", "acessivel")
    acessivel = forms.BooleanField(label="Usar rota acessível", required=False)
    origem_latitude = forms.FloatField(min_value=-90, max_value=90, widget=forms.HiddenInput)
    origem_longitude = forms.FloatField(min_value=-180, max_value=180, widget=forms.HiddenInput)
    chegada = forms.ModelChoiceField(
        queryset=AcessoExterno.objects.none(),
        label="Chegada no prédio",
        empty_label="Escolha um acesso",
        widget=forms.Select(attrs={"class": "campo"}),
    )

    def __init__(self, predio, *args, **kwargs):
        super().__init__(predio, *args, **kwargs)
        acessos = (
            AcessoExterno.objects.filter(ponto__andar__predio=predio)
            .select_related("ponto__andar__predio")
            .order_by("ponto__andar__numero", "ponto__nome", "pk")
        )
        campo = self.fields["chegada"]
        campo.queryset = acessos
        campo.label_from_instance = lambda acesso: self.rotulo_local(acesso.ponto)
        primeiro_acesso = acessos.first()
        if primeiro_acesso:
            self.initial["chegada"] = primeiro_acesso.pk
        else:
            campo.required = False
            campo.empty_label = "Referência do prédio"


class OrigemRotaMapaForm(forms.Form):
    origem = forms.CharField(max_length=32)
    origem_latitude = forms.FloatField(min_value=-90, max_value=90, required=False)
    origem_longitude = forms.FloatField(min_value=-180, max_value=180, required=False)
    acessivel = forms.BooleanField(required=False)

    def clean_origem(self):
        chave = self.cleaned_data["origem"]
        if chave in ("gps", "mapa"):
            return chave
        local = local_por_chave(chave)
        if local is None:
            raise forms.ValidationError("Selecione uma origem cadastrada.")
        return local

    def clean(self):
        dados = super().clean()
        tipo = dados.get("origem")
        if tipo in ("gps", "mapa"):
            latitude, longitude = dados.get("origem_latitude"), dados.get("origem_longitude")
            if latitude is None or longitude is None:
                self.add_error("origem", "Informe as coordenadas da origem selecionada.")
            else:
                nome = "Minha localização" if tipo == "gps" else "Ponto marcado no mapa"
                dados["origem"] = OrigemMapa(nome, latitude, longitude)
        return dados


class RotaMapaForm(OrigemRotaMapaForm):
    destino = forms.CharField(max_length=32)

    def clean_destino(self):
        local = local_por_chave(self.cleaned_data["destino"])
        if local is None:
            raise forms.ValidationError("Selecione um destino cadastrado.")
        return local


class LocaisProximosForm(OrigemRotaMapaForm):
    categoria = forms.ChoiceField(choices=CATEGORIAS_PROXIMAS)
