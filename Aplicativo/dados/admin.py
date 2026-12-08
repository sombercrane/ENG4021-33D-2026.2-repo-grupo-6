from django.contrib import admin
from .models import (
    AcessoExterno, Andar, Conexao, ConexaoExterna, Espaco, Ponto, Predio, RegistroInventario, TipoEspaco, TipoPonto,
)


@admin.register(Predio)
class PredioAdmin(admin.ModelAdmin):
    list_display = ("sigla", "nome", "endereco")
    search_fields = ("nome", "sigla", "endereco")


@admin.register(Andar)
class AndarAdmin(admin.ModelAdmin):
    list_display = ("predio", "numero", "nome")
    list_filter = ("predio",)
    search_fields = ("nome", "predio__nome", "predio__sigla")


@admin.register(TipoEspaco)
class TipoEspacoAdmin(admin.ModelAdmin):
    list_display = ("nome", "cor")
    search_fields = ("nome",)


@admin.register(Espaco)
class EspacoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome", "andar", "tipo", "publicado", "acessivel")
    list_filter = ("publicado", "tipo", "acessivel", "andar__predio")
    autocomplete_fields = ("ponto_acesso",)
    search_fields = (
        "nome",
        "codigo",
        "andar__nome",
        "andar__predio__nome",
        "andar__predio__sigla",
    )


@admin.register(RegistroInventario)
class RegistroInventarioAdmin(admin.ModelAdmin):
    list_display = ("identificador", "nome", "setor", "pavimento_publicado", "situacao", "local_cadastrado")
    list_filter = ("situacao", "categoria", "setor")
    list_select_related = ("espaco", "predio", "acesso_externo__ponto")
    search_fields = ("identificador", "nome", "codigo_publicado", "setor")
    autocomplete_fields = ("espaco", "predio", "acesso_externo")

    @admin.display(description="Local cadastrado")
    def local_cadastrado(self, registro):
        return registro.espaco or registro.predio or registro.acesso_externo


@admin.register(TipoPonto)
class TipoPontoAdmin(admin.ModelAdmin):
    list_display = ("nome", "icone", "cor")
    search_fields = ("nome", "descricao")


@admin.register(Ponto)
class PontoAdmin(admin.ModelAdmin):
    list_display = ("nome", "andar", "tipo_ponto", "posicao_x", "posicao_y")
    list_filter = ("tipo_ponto", "andar__predio")
    search_fields = ("nome", "descricao", "andar__nome", "andar__predio__nome")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("andar__predio", "tipo_ponto")


@admin.register(Conexao)
class ConexaoAdmin(admin.ModelAdmin):
    list_display = ("origem", "destino", "tipo", "distancia_m", "validada", "acessibilidade_verificada")
    list_filter = ("origem__andar__predio", "tipo", "validada", "acessibilidade_verificada")
    list_select_related = ("origem__andar__predio", "destino__andar__predio")
    autocomplete_fields = ("origem", "destino")
    search_fields = ("nome", "origem__nome", "destino__nome")

    def get_changeform_initial_data(self, request):
        iniciais = super().get_changeform_initial_data(request)
        return {"tipo": Conexao.Tipo.A_CONFIRMAR, "validada": False, **iniciais}


@admin.register(AcessoExterno)
class AcessoExternoAdmin(admin.ModelAdmin):
    list_display = ("__str__", "tipo", "ponto", "latitude", "longitude", "acessibilidade_verificada")
    list_filter = ("tipo", "ponto__andar__predio", "acessibilidade_verificada")
    list_select_related = ("ponto__andar__predio",)
    autocomplete_fields = ("ponto",)
    search_fields = ("nome", "ponto__nome", "ponto__andar__predio__nome")


@admin.register(ConexaoExterna)
class ConexaoExternaAdmin(admin.ModelAdmin):
    list_display = ("nome", "origem", "destino", "tipo", "distancia_m", "validada", "acessibilidade_verificada")
    list_filter = ("tipo", "validada", "acessibilidade_verificada", "bidirecional")
    list_select_related = ("origem__ponto", "destino__ponto")
    autocomplete_fields = ("origem", "destino")
    search_fields = ("nome", "origem__nome", "destino__nome")
