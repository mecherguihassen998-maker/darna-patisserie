from .panier import nombre_articles


def panier(request):
    """Le nombre d'articles du panier, pour l'en-tête de chaque page."""
    return {"panier_nombre": nombre_articles(request)}
