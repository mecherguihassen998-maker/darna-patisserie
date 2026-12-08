from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.template.response import TemplateResponse
from django.urls import path

from .forms import ImportCatalogueForm
from .importation import FichierInvalide, importer_catalogue
from .models import ImportCatalogue, Occasion, Produit, TauxTVA, TypePatisserie


@admin.register(TauxTVA)
class TauxTVAAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "taux_pb")


@admin.register(Occasion)
class OccasionAdmin(admin.ModelAdmin):
    list_display = ("nom", "nom_ar", "slug", "ordre")
    list_editable = ("ordre",)
    prepopulated_fields = {"slug": ("nom",)}


@admin.register(TypePatisserie)
class TypePatisserieAdmin(admin.ModelAdmin):
    list_display = ("nom", "nom_ar", "slug")
    prepopulated_fields = {"slug": ("nom",)}


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ("sku", "nom", "occasion", "prix_affiche", "stock", "stock_reserve", "actif", "en_vedette")
    list_filter = ("actif", "en_vedette", "occasion", "types", "taux_tva")
    search_fields = ("sku", "nom", "nom_ar")
    filter_horizontal = ("types",)
    readonly_fields = ("stock_reserve", "cree_le", "modifie_le")  # la réservation ne change que par le service de stock
    fieldsets = (
        (None, {"fields": ("sku", "nom", "nom_ar", "occasion", "types", "actif", "en_vedette")}),
        ("Prix et stock", {"fields": ("prix_ttc_millimes", "taux_tva", "stock", "stock_reserve")}),
        ("Fiche", {"fields": ("accroche", "description", "ingredients", "allergenes", "poids_g", "nb_pieces", "conservation_jours", "photo")}),
        ("Dates", {"fields": ("cree_le", "modifie_le")}),
    )

    @admin.display(description="Prix TTC", ordering="prix_ttc_millimes")
    def prix_affiche(self, produit: Produit) -> str:
        return produit.prix.en_texte()

    def get_urls(self):
        return [path("importer/", self.admin_site.admin_view(self.vue_import), name="catalogue_produit_importer"), *super().get_urls()]

    def vue_import(self, request):
        """Écran d'import : on choisit le fichier, on simule, on lit le rapport, puis on importe pour de vrai."""
        if not (self.has_add_permission(request) and self.has_change_permission(request)):
            raise PermissionDenied
        form = ImportCatalogueForm(request.POST or None, request.FILES or None)
        rapport = None
        if request.method == "POST" and form.is_valid():
            simulation = request.POST.get("action") != "importer"
            fichier = form.cleaned_data["fichier"]
            try:
                rapport = importer_catalogue(
                    fichier.read(), simulation=simulation, nom_fichier=fichier.name, auteur=f"admin:{request.user.email}"
                )
            except FichierInvalide as erreur:
                form.add_error("fichier", str(erreur))
            else:
                if not simulation:
                    messages.success(
                        request,
                        f"Import terminé : {len(rapport.crees)} créé(s), {len(rapport.mis_a_jour)} mis à jour, "
                        f"{len(rapport.rejetees)} ligne(s) rejetée(s).",
                    )
        contexte = {
            **self.admin_site.each_context(request), "opts": self.model._meta, "title": "Importer un catalogue CSV",
            "form": form, "rapport": rapport,
        }
        return TemplateResponse(request, "admin/catalogue/produit/importer.html", contexte)


@admin.register(ImportCatalogue)
class ImportCatalogueAdmin(admin.ModelAdmin):
    """Journal en lecture seule : on ne réécrit pas l'histoire des imports."""

    list_display = ("cree_le", "simulation", "nom_fichier", "auteur", "nb_crees", "nb_mis_a_jour", "nb_inchanges", "nb_rejetees")
    list_filter = ("simulation",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
