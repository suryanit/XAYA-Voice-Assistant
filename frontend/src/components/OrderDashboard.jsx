import { useEffect, useState, useCallback } from 'react';
import { Package, Truck, CheckCircle, RotateCcw, Clock, MapPin, RefreshCw } from 'lucide-react';

const statusConfig = {
  PENDING:          { color: 'bg-yellow-100 text-yellow-700 border-yellow-200',  icon: Clock,       label: 'Pending' },
  PROCESSING:       { color: 'bg-blue-100 text-blue-700 border-blue-200',        icon: Package,     label: 'Processing' },
  SHIPPED:          { color: 'bg-indigo-100 text-indigo-700 border-indigo-200',  icon: Truck,       label: 'Shipped' },
  DELIVERED:        { color: 'bg-green-100 text-green-700 border-green-200',    icon: CheckCircle, label: 'Delivered' },
  RETURN_REQUESTED: { color: 'bg-orange-100 text-orange-700 border-orange-200',icon: RotateCcw,   label: 'Return Requested' },
  RETURNED:         { color: 'bg-red-100 text-red-700 border-red-200',          icon: RotateCcw,   label: 'Returned' },
  REFUNDED:         { color: 'bg-emerald-100 text-emerald-700 border-emerald-200', icon: CheckCircle, label: 'Refunded' },
  CANCELLED:        { color: 'bg-gray-100 text-gray-500 border-gray-200',       icon: Clock,       label: 'Cancelled' },
};


const OrderDashboard = () => {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchOrders = useCallback(async () => {
    setLoading(true);
    try {
      const isSecure = window.location.protocol === 'https:';
      const protocol = isSecure ? 'https://' : 'http://';
      const baseUrl = `${protocol}${window.location.hostname}:8000`;
      const session = localStorage.getItem('hackathon_session') || '';
      const userId = session.replace(/_\d+$/, '');
      const res = await fetch(`${baseUrl}/orders?user_id=${encodeURIComponent(userId)}`);
      const data = await res.json();
      data.sort((a, b) => a.order_id.localeCompare(b.order_id));
      setOrders(data);
    } catch (err) {
      console.error('Failed to fetch orders:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOrders();
  }, [fetchOrders]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-8 h-8 border-3 border-blue-200 border-t-blue-600 rounded-full animate-spin"></div>
      </div>
    );
  }

  if (orders.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center text-gray-400">
        <p>No orders found.</p>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar space-y-3 pr-1">
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs text-gray-400">{orders.length} orders</span>
        <button
          onClick={fetchOrders}
          disabled={loading}
          className="flex items-center gap-1.5 text-xs text-blue-600 hover:text-blue-800 transition-colors disabled:opacity-50"
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>
      {orders.map(order => {
        const config = statusConfig[order.status] || statusConfig.PENDING;
        const StatusIcon = config.icon;
        const items = order.items || [];

        return (
          <div key={order.order_id} className="border border-gray-200 rounded-xl p-4 bg-white hover:shadow-md transition-shadow">
            {/* Header row */}
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <span className="font-bold text-gray-800 text-sm">#{order.order_id}</span>
                <span className={`text-xs font-semibold px-2.5 py-0.5 rounded-full border flex items-center gap-1 ${config.color}`}>
                  <StatusIcon size={12} />
                  {config.label}
                </span>
              </div>
              <span className="text-lg font-bold text-gray-800">
                ${order.total?.toFixed(2) || '0.00'}
              </span>
            </div>

            {/* Items */}
            <div className="space-y-1 mb-3">
              {items.map((item, i) => (
                <div key={i} className="flex justify-between text-sm">
                  <span className="text-gray-600">{item.name} {item.qty > 1 ? `×${item.qty}` : ''}</span>
                  <span className="text-gray-500 font-medium">${item.price?.toFixed(2)}</span>
                </div>
              ))}
            </div>

            {/* Footer */}
            <div className="flex items-center justify-between text-xs text-gray-400 pt-2 border-t border-gray-100">
              <div className="flex items-center gap-1">
                <MapPin size={11} />
                <span className="truncate max-w-48">{order.shipping_address}</span>
              </div>
              <span>{order.order_date}</span>
            </div>

            {/* Tracking number if shipped */}
            {order.tracking_number && (
              <div className="mt-2 text-xs bg-indigo-50 text-indigo-700 px-3 py-1.5 rounded-lg font-mono">
                📦 Tracking: {order.tracking_number}
              </div>
            )}

            {/* Refund status if returned */}
            {order.refund_status && (
              <div className="mt-2 text-xs bg-red-50 text-red-600 px-3 py-1.5 rounded-lg">
                💰 Refund: {order.refund_status}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};

export default OrderDashboard;
