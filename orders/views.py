from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from decimal import Decimal
from products.models import Product, Promocode
from .models import Order, Card, CardItem, OrderItem

@login_required(login_url='login')
def add_card(request):
    if request.method == "POST":
        product_id = request.POST.get('product_id')
        quantity = int(request.POST.get('quantity', 1))

        product = get_object_or_404(Product, pk=product_id)
        card, created = Card.objects.get_or_create(user=request.user)
        card_item = CardItem.objects.filter(card=card, product=product).first()

        if card_item is None:
            CardItem.objects.create(card=card, product=product, quantity=quantity)
            return JsonResponse({'status': 'success', 'message': 'Added successfully'})

        card_item.quantity += quantity
        card_item.save()
        return JsonResponse({'status': 'success', 'message': f'Quantity: {quantity}-ga oshdi'})
    return JsonResponse({'status': 'error'}, status=400)

@login_required(login_url="login")
def my_cart(request):
    """Savatdagi ma'lumotlarni JSON formatda qaytaradi (Sidebar uchun)"""
    card, _ = Card.objects.get_or_create(user=request.user)
    cart_items = card.items.all().select_related('product')

    data = []
    total_price_all = Decimal('0.00')
    for item in cart_items:
        item_total = Decimal(item.total_price)
        total_price_all += item_total
        data.append({
            "id": item.id,
            "product_id": item.product.id if item.product else None,
            "card_id": str(card.id),
            "title": item.product.title if item.product else "O'chirilgan mahsulot",
            "price": float(item_total),
            "quantity": item.quantity,
            "image": item.product.images.first().photo.url if item.product and item.product.images.exists() else "",
        })

    return JsonResponse({
        'status': 'success',
        'cart_items': data,
        'total_price': float(total_price_all),
        'total_count': sum(i.quantity for i in cart_items)
    })

@login_required(login_url="login")
def checkout_page(request):
    """Alohida checkout.html sahifasini render qiladi"""
    card = Card.objects.filter(user=request.user).first()
    if not card or not card.items.exists():
        return redirect('index')

    cart_items = card.items.all().select_related('product')
    total_cost = sum(item.total_price for item in cart_items)

    context = {
        'cart_items': cart_items,
        'total_cost': total_cost,
        'balance': request.user.balance.amount
    }
    return render(request, "checkout.html", context)

@login_required(login_url="login")
def check_promo(request):
    """Promokodni tekshirish (AJAX orqali checkout sahifasida ishlaydi)"""
    code = request.GET.get('code')
    total_cart_sum = Decimal(request.GET.get('total', 0))

    promo = Promocode.objects.filter(
        code=code,
        expiry_date__gt=timezone.now(),
        usage_count__gt=0
    ).first()

    if not promo:
        return JsonResponse({'status': 404, 'message': 'Promokod xato yoki muddati o\'tgan'})
    
    if total_cart_sum < promo.min_amount:
        return JsonResponse({
            'status': 400, 
            'message': f'Kamida ${promo.min_amount}lik savdo qiling'
        })

    return JsonResponse({
        'status': 200, 
        'discount': float(promo.amount),
        'new_total': float(total_cart_sum - promo.amount),
        'message': 'Promokod qo\'llanildi!'
    })

@login_required(login_url="login")
def create_order(request):
    if request.method == 'POST':
        address = request.POST.get('address')
        promo_code = request.POST.get('promo_code')
        
        card = Card.objects.filter(user=request.user).first()
        if not card or not card.items.exists():
            return JsonResponse({'status': 400, 'message': 'Savatchangiz bo\'sh'})

        total_cost = sum(item.total_price for item in card.items.all())
        promo_obj = None

        if promo_code:
            promo_obj = Promocode.objects.filter(
                code=promo_code, expiry_date__gt=timezone.now(), usage_count__gt=0
            ).first()
            if promo_obj and total_cost >= promo_obj.min_amount:
                total_cost -= promo_obj.amount
            elif promo_obj:
                return JsonResponse({'status': 400, 'message': 'Minimal summa yetarli emas'})

        cash = request.user.balance
        if total_cost > cash.amount:
            return JsonResponse({'status': 400, 'message': 'Mablag\' yetarli emas'})

        order = Order.objects.create(user=request.user, address=address, status='paid')
        for i in card.items.all():
            OrderItem.objects.create(
                order=order, product=i.product, 
                quantity=i.quantity, total_price=i.total_price
            )
        
        cash.amount -= total_cost
        cash.save()

        if promo_obj:
            promo_obj.usage_count -= 1
            promo_obj.save()

        card.items.all().delete()
        return JsonResponse({'status': 201, 'message': 'Buyurtma yaratildi!'})

@login_required(login_url="login")
def decrease_cart_item(request, item_id):
    if request.method == "POST":
        card = Card.objects.filter(user=request.user).first()
        card_item = get_object_or_404(CardItem, id=item_id, card=card)
        card_item.quantity -= 1
        if card_item.quantity <= 0:
            card_item.delete()
            return JsonResponse({"status": "success", "message": "removed"})
        card_item.save()
        return JsonResponse({"status": "success"})
    return JsonResponse({"status": "error"}, status=400)

@login_required(login_url="login")
def remove_cart_item(request, item_id):
    if request.method == "POST":
        card = Card.objects.filter(user=request.user).first()
        card.items.filter(id=item_id).delete()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'status': 'error'}, status=400)

@login_required(login_url='login')
def clear_cart(request, card_id):
    if request.method == "POST":
        card = get_object_or_404(Card, id=card_id, user=request.user)
        card.items.all().delete()
        return JsonResponse({"status": 'success'})
    return JsonResponse({"status": "error"}, status=400)

@login_required(login_url="login")
def my_orders(request):
    done_orders = request.user.orders.filter(status='done').prefetch_related('items__product')
    new_orders = request.user.orders.filter(status='paid').prefetch_related('items__product') if request.GET.get("new") else Order.objects.none()
    cancelled_orders = request.user.orders.filter(status='cancelled').prefetch_related('items__product') if request.GET.get("cancelled") else Order.objects.none()
    
    return render(request, "my_orders.html", {
        "done_orders": done_orders,
        "new_orders": new_orders,
        "cancelled_orders": cancelled_orders
    })