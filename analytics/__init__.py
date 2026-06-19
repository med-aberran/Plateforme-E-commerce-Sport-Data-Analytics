"""
ABR_STORE - Module Analytics
Analyse des ventes, revenus, comportements clients
"""

import io
import base64
import random
from datetime import datetime, timedelta
from collections import defaultdict

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns


# ============================================================
# PALETTE ABR_STORE
# ============================================================
PRIMARY   = '#FF6B2B'
SECONDARY = '#1A1A2E'
ACCENT    = '#E94560'
LIGHT     = '#F8F9FA'
DARK      = '#16213E'
COLORS    = [PRIMARY, ACCENT, '#00D4FF', '#FFD700', '#7B2FBE', '#00C896', '#FF9800', '#4CAF50']

sns.set_theme(style='darkgrid', palette=[PRIMARY, ACCENT, '#00D4FF', '#FFD700'])
plt.rcParams.update({
    'figure.facecolor': SECONDARY,
    'axes.facecolor': DARK,
    'axes.labelcolor': 'white',
    'xtick.color': 'white',
    'ytick.color': 'white',
    'text.color': 'white',
    'grid.color': '#2a2a4a',
    'font.family': 'DejaVu Sans',
})


def _fig_to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight', dpi=120,
                facecolor=fig.get_facecolor())
    buf.seek(0)
    data = base64.b64encode(buf.read()).decode('utf-8')
    plt.close(fig)
    return data


def _get_demo_orders():
    """Génère des données de commandes simulées sur 90 jours."""
    random.seed(42)
    np.random.seed(42)
    categories = ['Football', 'Running', 'Basketball', 'Tennis', 'Fitness',
                  'Natation', 'Cyclisme', 'Randonnée']
    products = [
        ('Maillot d\'équipe du Maroc', 245.99, 'Football'),
        ('Maillot de FC Barcelona', 255.99, 'Football'),
        ('Ballon Football Pro', 45.99, 'Football'),
        ('Crampons Elite', 129.99, 'Football'),
        ('Chaussures Running Boost', 159.99, 'Running'),
        ('Short Running', 34.99, 'Running'),
        ('Ballon Basketball', 79.99, 'Basketball'),
        ('Raquette Tennis Pro', 219.99, 'Tennis'),
        ('Haltères 10kg', 54.99, 'Fitness'),
        ('Tapis Yoga', 39.99, 'Fitness'),
        ('Maillot Natation', 49.99, 'Natation'),
        ('Vélo de Route Carbon', 1299.99, 'Cyclisme'),
        ('Chaussures Randonnée', 179.99, 'Randonnée'),
        ('Montre GPS Sport', 249.99, 'Running'),
        ('Genouillère Sport', 24.99, 'Fitness'),
        ('Casque Cyclisme', 89.99, 'Cyclisme'),
        ('Corde à Sauter', 19.99, 'Fitness'),
    ]
    rows = []
    for day in range(90):
        date = datetime.now() - timedelta(days=89 - day)
        n = random.randint(2, 12)
        for _ in range(n):
            prod = random.choice(products)
            qty = random.randint(1, 4)
            hour = random.randint(8, 22)
            rows.append({
                'date': date.date(),
                'month': date.strftime('%Y-%m'),
                'day_of_week': date.strftime('%A'),
                'hour': hour,
                'product': prod[0],
                'price': prod[1],
                'category': prod[2],
                'quantity': qty,
                'revenue': prod[1] * qty,
            })
    return pd.DataFrame(rows)


def generate_dashboard_stats():
    """KPIs pour le tableau de bord admin."""
    df = _get_demo_orders()
    today = datetime.now().date()
    this_month = datetime.now().strftime('%Y-%m')

    return {
        'total_revenue': round(df['revenue'].sum(), 2),
        'monthly_revenue': round(df[df['month'] == this_month]['revenue'].sum(), 2),
        'total_orders': len(df.groupby('date')),
        'today_orders': len(df[df['date'] == today]),
        'best_product': df.groupby('product')['revenue'].sum().idxmax(),
        'best_category': df.groupby('category')['revenue'].sum().idxmax(),
        'avg_order_value': round(df.groupby('date')['revenue'].sum().mean(), 2),
        'total_products_sold': int(df['quantity'].sum()),
    }


def get_sales_chart():
    """Histogramme des ventes des 30 derniers jours."""
    df = _get_demo_orders()
    daily = df.groupby('date')['quantity'].sum().reset_index()
    daily = daily.tail(30)

    fig, ax = plt.subplots(figsize=(10, 4), facecolor=SECONDARY)
    ax.set_facecolor(DARK)
    bars = ax.bar(range(len(daily)), daily['quantity'],
                  color=PRIMARY, alpha=0.85, width=0.7, zorder=3)

    # gradient sur les barres
    for bar in bars:
        bar.set_linewidth(0)

    ax.set_title('Ventes Quotidiennes — 30 derniers jours', color='white', fontsize=13, pad=12)
    ax.set_ylabel('Unités vendues', color='#aaa', fontsize=10)
    ax.set_xticks(range(0, len(daily), 5))
    ax.set_xticklabels([str(d) for d in daily['date'].iloc[::5]], rotation=30, ha='right', fontsize=8)
    ax.spines[:].set_visible(False)
    ax.yaxis.grid(True, alpha=0.3, zorder=0)
    fig.tight_layout()
    return _fig_to_b64(fig)


def get_revenue_chart():
    """Courbe du chiffre d'affaires mensuel."""
    df = _get_demo_orders()
    monthly = df.groupby('month')['revenue'].sum().reset_index()

    fig, ax = plt.subplots(figsize=(10, 4), facecolor=SECONDARY)
    ax.set_facecolor(DARK)
    x = range(len(monthly))

    ax.plot(x, monthly['revenue'], color=PRIMARY, linewidth=2.5, marker='o',
            markersize=7, markerfacecolor='white', markeredgecolor=PRIMARY, zorder=5)
    
    ax.fill_between(x, monthly['revenue'], alpha=0.15, color=PRIMARY)
    ax.set_title("Évolution du Chiffre d'Affaires Mensuel", color='white', fontsize=13, pad=12)
    ax.set_ylabel("CA (€)", color='#aaa', fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(monthly['month'], rotation=30, ha='right', fontsize=8)
    ax.spines[:].set_visible(False)
    ax.yaxis.grid(True, alpha=0.3)
    fig.tight_layout()
    return _fig_to_b64(fig)


def get_category_pie():
    """Diagramme circulaire par catégorie."""
    df = _get_demo_orders()
    by_cat = df.groupby('category')['revenue'].sum().sort_values(ascending=False)

    fig, ax = plt.subplots(figsize=(8, 6), facecolor=SECONDARY)
    ax.set_facecolor(SECONDARY)
    wedges, texts, autotexts = ax.pie(by_cat.values,labels=by_cat.index,
                                      autopct='%1.1f%%',colors=COLORS[:len(by_cat)],
                                      startangle=140,pctdistance=0.82,
                                      wedgeprops={'linewidth': 2, 'edgecolor': SECONDARY, 'width': 0.6},
    )
    for t in texts:
        t.set_color('white')
        t.set_fontsize(9)
    for at in autotexts:
        at.set_color('white')
        at.set_fontsize(8)
        at.set_fontweight('bold')

    ax.set_title('Répartition du CA par Catégorie', color='white', fontsize=13, pad=12)
    fig.tight_layout()
    return _fig_to_b64(fig)


def get_top_products_chart():
    """Barres horizontales des top produits."""
    df = _get_demo_orders()
    top = df.groupby('product')['revenue'].sum().sort_values(ascending=True).tail(10)

    fig, ax = plt.subplots(figsize=(10, 5), facecolor=SECONDARY)
    ax.set_facecolor(DARK)
    colors_grad = [PRIMARY if i >= len(top) - 3 else '#4a90d9'
                   for i in range(len(top))]
    bars = ax.barh(top.index, top.values, 
                   color=colors_grad, height=0.6, zorder=3
                   )
    for bar, val in zip(bars, top.values):
        ax.text(val + max(top.values) * 0.01, bar.get_y() + bar.get_height() / 2,
                f'€{val:,.0f}', va='center', color='white', fontsize=8)

    ax.set_title('Top 10 Produits par Chiffre d\'Affaires', color='white', fontsize=13, pad=12)
    ax.set_xlabel("CA (€)", color='#aaa', fontsize=10)
    ax.spines[:].set_visible(False)
    ax.xaxis.grid(True, alpha=0.3, zorder=0)
    fig.tight_layout()
    return _fig_to_b64(fig)


def get_heatmap_chart():
    """Heatmap jour × heure des commandes."""
    df = _get_demo_orders()
    days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    days_fr = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']

    pivot = df.groupby(['day_of_week', 'hour'])['quantity'].sum().unstack(fill_value=0)
    pivot = pivot.reindex([d for d in days_order if d in pivot.index])

    fig, ax = plt.subplots(figsize=(12, 5), facecolor=SECONDARY)
    ax.set_facecolor(DARK)
    cmap = sns.color_palette("YlOrRd", as_cmap=True)
    
    sns.heatmap(pivot, ax=ax, cmap=cmap, linewidths=0.3, linecolor=SECONDARY,
                cbar_kws={'shrink': 0.8, 'label': 'Unités'})
    ax.set_title("Comportement d'Achat : Heure × Jour de la Semaine",
                 color='white', fontsize=13, pad=12)
    ax.set_xlabel("Heure de la journée", color='#aaa')
    ax.set_ylabel("Jour", color='#aaa')
    yticklabels = [days_fr[days_order.index(t.get_text())]
                   if t.get_text() in days_order else t.get_text()
                   for t in ax.get_yticklabels()]
    ax.set_yticklabels(yticklabels, rotation=0)
    ax.tick_params(colors='white')
    fig.tight_layout()
    return _fig_to_b64(fig)


def get_monthly_stats():
    """Stats tabulaires mensuelles."""
    df = _get_demo_orders()
    stats = df.groupby('month').agg(
        orders=('date', 'nunique'),
        units=('quantity', 'sum'),
        revenue=('revenue', 'sum'),
    ).reset_index()
    stats['revenue'] = stats['revenue'].round(2)
    stats['avg_order'] = (stats['revenue'] / stats['orders']).round(2)
    return stats.tail(6).to_dict('records')
