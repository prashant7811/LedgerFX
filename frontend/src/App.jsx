import React, { useState } from 'react';
import { Routes, Route, NavLink, Link, useLocation } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import {
  LayoutDashboard,
  UploadCloud,
  FileText,
  AlertCircle,
  ClipboardList,
  ArrowLeftRight,
  Menu,
  X,
  Plus,
  SlidersHorizontal,
} from 'lucide-react';
import { listPendingReviews } from './services/api';
import Dashboard from './pages/Dashboard';
import InvoiceUpload from './pages/InvoiceUpload';
import InvoiceList from './pages/InvoiceList';
import InvoiceDetail from './pages/InvoiceDetail';
import ReviewQueue from './pages/ReviewQueue';
import PurchaseOrders from './pages/PurchaseOrders';
import MatchingSettings from './pages/MatchingSettings';

export default function App() {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const location = useLocation();

  const { data: pendingReviews = [] } = useQuery({
    queryKey: ['pendingReviews'],
    queryFn: listPendingReviews,
  });

  const navItems = [
    { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
    { to: '/upload', label: 'Process Invoice', icon: UploadCloud },
    { to: '/invoices', label: 'Invoices', icon: FileText },
    {
      to: '/review',
      label: 'Review Queue',
      icon: AlertCircle,
      badge: pendingReviews.length > 0 ? pendingReviews.length : null,
    },
    { to: '/purchase-orders', label: 'Purchase Orders', icon: ClipboardList },
    { to: '/settings', label: 'Tolerance & Rules', icon: SlidersHorizontal },
  ];

  const SidebarContent = () => (
    <div className="flex flex-col h-full">
      {/* Brand */}
      <div className="px-5 py-5 border-b border-slate-200/80 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5 group" onClick={() => setMobileNavOpen(false)}>
          <div className="w-8 h-8 rounded-lg bg-slate-900 text-teal-400 flex items-center justify-center shadow-sm group-hover:bg-teal-700 group-hover:text-white transition-colors">
            <ArrowLeftRight className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-slate-900">LedgerFX</div>
            <div className="text-[11px] text-slate-500 font-medium">AP Reconciliation</div>
          </div>
        </Link>
        <button
          className="lg:hidden p-1.5 rounded-md text-slate-500 hover:bg-slate-100"
          onClick={() => setMobileNavOpen(false)}
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Primary CTA */}
      <div className="px-4 pt-4 pb-2">
        <Link
          to="/upload"
          onClick={() => setMobileNavOpen(false)}
          className="flex items-center justify-center gap-2 w-full py-2.5 px-3 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold shadow-sm transition-all active:scale-[0.99]"
        >
          <Plus className="w-4 h-4 text-teal-400" />
          Upload Invoice
        </Link>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-3 space-y-1">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMobileNavOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between px-3 py-2 rounded-lg text-[13px] font-medium transition-colors ${
                  isActive
                    ? 'bg-teal-50 text-teal-900 font-semibold'
                    : 'text-slate-600 hover:bg-slate-100/80 hover:text-slate-900'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <span className="flex items-center gap-2.5">
                    <Icon className={`w-4 h-4 ${isActive ? 'text-teal-700' : 'text-slate-400'}`} />
                    {item.label}
                  </span>
                  {item.badge != null && (
                    <span className="px-2 py-0.5 text-[11px] font-mono font-semibold rounded-full bg-amber-100 text-amber-800">
                      {item.badge}
                    </span>
                  )}
                </>
              )}
            </NavLink>
          );
        })}
      </nav>

      {/* Footer Info */}
      <div className="p-4 border-t border-slate-200/80">
        <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            Multi-Currency Engine
          </div>
          <p className="mt-1 text-[11px] text-slate-500 leading-relaxed">
            Deterministic FX conversion & PO tolerance validation active.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-canvas">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 bg-white border-r border-slate-200/80 sticky top-0 h-screen">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileNavOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileNavOpen(false)}
              className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs z-40 lg:hidden"
            />
            <motion.aside
              initial={{ x: -260 }}
              animate={{ x: 0 }}
              exit={{ x: -260 }}
              transition={{ type: 'spring', damping: 28, stiffness: 300 }}
              className="fixed inset-y-0 left-0 w-64 bg-white border-r border-slate-200 z-50 lg:hidden"
            >
              <SidebarContent />
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Mobile Top Bar */}
        <header className="lg:hidden bg-white border-b border-slate-200/80 px-4 py-3 flex items-center justify-between sticky top-0 z-30">
          <button
            onClick={() => setMobileNavOpen(true)}
            className="p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="text-sm font-bold text-slate-900">LedgerFX</span>
          <Link to="/upload" className="text-xs font-semibold text-teal-700">
            + Upload
          </Link>
        </header>

        <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.16, ease: 'easeOut' }}
            >
              <Routes location={location}>
                <Route path="/" element={<Dashboard />} />
                <Route path="/upload" element={<InvoiceUpload />} />
                <Route path="/invoices" element={<InvoiceList />} />
                <Route path="/invoices/:id" element={<InvoiceDetail />} />
                <Route path="/review" element={<ReviewQueue />} />
                <Route path="/purchase-orders" element={<PurchaseOrders />} />
                <Route path="/settings" element={<MatchingSettings />} />
              </Routes>
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
