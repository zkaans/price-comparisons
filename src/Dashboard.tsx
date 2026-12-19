
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import './Dashboard.css'
import {
  categories as apiCategories,
  search as apiSearch,
  liveSearch as apiLiveSearch,
  detail as apiDetail,
  compare as apiCompare,
  history as apiHistory,
  checkout as apiCheckout,
  orders as apiOrders,
  alerts as apiAlerts,
  createAlert as apiCreateAlert,
  removeAlert as apiRemoveAlert,
  listen,
  download
} from './client'

type DashboardProps = {
  onLogout: () => void
}

type Listing = {
  listing_id: number
  store_id: number
  store: string
  url: string
  current_price: string | null
  in_stock: boolean
  is_active: boolean
  available: boolean
}

type Product = {
  id: number
  name: string
  category: string
  category_id: number
  brand: string
  price: number | null
  store: string | null
  image: string
  description: string
  listingId: number | null
}

type ProductDetail = {
  specs?: Record<string, unknown>
  listings: Listing[]
}

type HistoryPoint = {
  listing_id: number
  store: string
  recorded_at: string
  price: string
}

type PriceAlert = {
  id: number
  product_id: number
  product_name: string
  target_price: string
  is_triggered: boolean
}

type Order = {
  id: number
  created_at: string
  status: string
  total_amount: string
  items: {
    listing_id: number
    quantity: number
    product_name: string
    store: string
    unit_price: string
    line_total: string
  }[]
}

type UserProfile = {
  fullName: string
  email: string
  phone: string
  emailNotifications: boolean
  priceDropAlerts: boolean
}

type Category = {
  id: number
  name: string
}

function Dashboard({ onLogout }: DashboardProps) {
  const [products, setProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [loadingProducts, setLoadingProducts] = useState(true)
  const [productError, setProductError] = useState('')

  const [activePage, setActivePage] = useState('Genel Bakış')
  const [search, setSearch] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('Tümü')
  const [sortOption, setSortOption] = useState('default')

  const [followedProducts, setFollowedProducts] = useState<number[]>(() =>
    JSON.parse(localStorage.getItem('followedProducts') || '[]')
  )

  const [compareProducts, setCompareProducts] = useState<number[]>(() =>
    JSON.parse(localStorage.getItem('compareProducts') || '[]')
  )

  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null)
  const [productDetail, setProductDetail] = useState<ProductDetail | null>(null)
  const [history, setHistory] = useState<HistoryPoint[]>([])
  const [comparisonData, setComparisonData] = useState<Record<number, Listing[]>>({})
  const [loadingDetail, setLoadingDetail] = useState(false)

  const [orders, setOrders] = useState<Order[]>([])
  const [alerts, setAlerts] = useState<PriceAlert[]>([])
  const [targetPrice, setTargetPrice] = useState('')
  const [priceAlertCreated, setPriceAlertCreated] = useState(false)

  const [notifications, setNotifications] = useState<string[]>([])
  const [message, setMessage] = useState('')
  const [liveResults, setLiveResults] = useState<
    { name: string; store: string; normalized_price: number; url: string }[]
  >([])
  const [liveLoading, setLiveLoading] = useState(false)
  const [liveNote, setLiveNote] = useState('')

  const [userProfile, setUserProfile] = useState<UserProfile>(() => {
    const saved = localStorage.getItem('userProfile')
    return saved
      ? JSON.parse(saved)
      : {
          fullName: 'Kullanıcı',
          email: '',
          phone: '',
          emailNotifications: true,
          priceDropAlerts: true
        }
  })

  const [settingsSaved, setSettingsSaved] = useState(false)

  const menuItems = [
    { name: 'Genel Bakış', icon: '⌂' },
    { name: 'Ürün Arama', icon: '⌕' },
    { name: 'Fiyat Karşılaştırma', icon: '⇄' },
    { name: 'Takip Ettiğim Ürünler', icon: '♡' },
    { name: 'Fiyat Alarmlarım', icon: '♧' },
    { name: 'Siparişlerim', icon: '▤' },
    { name: 'Hesap Ayarları', icon: '⚙' }
  ]

  const formatPrice = (price: number | string | null) =>
    price === null
      ? 'Fiyat bilgisi yok'
      : Number(price).toLocaleString('tr-TR', {
          style: 'currency',
          currency: 'TRY',
          maximumFractionDigits: 2
        })

  const formatDate = (date: string) =>
    new Date(date).toLocaleDateString('tr-TR')

  // Ürünleri ve kategorileri backend'den getir.
  const loadProducts = async () => {
    setLoadingProducts(true)
    setProductError('')

    try {
      const filters: Record<string, string> = {
        search,
        sort_by:
          sortOption === 'low'
            ? 'price_asc'
            : sortOption === 'high'
              ? 'price_desc'
              : sortOption === 'name'
                ? 'name'
                : 'id',
        page: '1',
        page_size: '100'
      }

      if (selectedCategory !== 'Tümü') {
        const category = categories.find((item) => item.name === selectedCategory)
        if (category) filters.category_id = String(category.id)
      }

      const result = await apiSearch(filters)

      const formatted: Product[] = result.items.map((item: any) => ({
        id: item.id,
        name: item.name,
        category: item.category,
        category_id: item.category_id,
        brand: item.brand,
        price: item.min_price === null ? null : Number(item.min_price),
        store: item.cheapest?.store ?? null,
        image: item.image_url ?? '',
        description: item.description ?? '',
        listingId: item.cheapest?.listing_id ?? null
      }))

      setProducts(formatted)
    } catch (error) {
      setProductError(
        error instanceof Error ? error.message : 'Ürünler yüklenemedi.'
      )
    } finally {
      setLoadingProducts(false)
    }
  }

  useEffect(() => {
    apiCategories()
      .then((data: Category[]) => setCategories(data))
      .catch(() => setCategories([]))

    apiOrders()
      .then((data: Order[]) => setOrders(data))
      .catch(() => setOrders([]))

    apiAlerts()
      .then((data: PriceAlert[]) => setAlerts(data))
      .catch(() => setAlerts([]))
  }, [])

  useEffect(() => {
    loadProducts()
  }, [search, selectedCategory, sortOption, categories])

  useEffect(() => {
    localStorage.setItem('followedProducts', JSON.stringify(followedProducts))
  }, [followedProducts])

  useEffect(() => {
    localStorage.setItem('compareProducts', JSON.stringify(compareProducts))
  }, [compareProducts])

  // Kullanıcı bilgilerini backend'den oku.
  useEffect(() => {
    import('./client').then(({ me }) => {
      me()
        .then((user: any) => {
          setUserProfile((previous) => ({
            ...previous,
            email: user.email,
            fullName: user.email.split('@')[0]
          }))
        })
        .catch(() => {})
    })
  }, [])

  // Canlı fiyat alarmı bildirimleri.
  useEffect(() => {
    const socket = listen((data: any) => {
      if (data?.type === 'ready') return
      const notification = data?.product_name
        ? `${data.product_name}: ${formatPrice(data.current_price)} (Hedef: ${formatPrice(data.target_price)})`
        : data?.message || 'Yeni fiyat bildirimi geldi.'

      setNotifications((previous) => [notification, ...previous])
    })

    return () => socket.close()
  }, [])

  const filteredProducts = useMemo(
    () =>
      products.filter(
        (product) =>
          activePage !== 'Takip Ettiğim Ürünler' ||
          followedProducts.includes(product.id)
      ),
    [products, activePage, followedProducts]
  )

  const sortedProducts = [...filteredProducts].sort((a, b) => {
    if (sortOption === 'low') return (a.price ?? Infinity) - (b.price ?? Infinity)
    if (sortOption === 'high') return (b.price ?? -Infinity) - (a.price ?? -Infinity)
    if (sortOption === 'name') return a.name.localeCompare(b.name)
    return 0
  })

  const toggleFollow = (id: number) => {
    setFollowedProducts((previous) =>
      previous.includes(id)
        ? previous.filter((item) => item !== id)
        : [...previous, id]
    )
  }

  const toggleCompare = async (id: number) => {
    if (compareProducts.includes(id)) {
      setCompareProducts((previous) => previous.filter((item) => item !== id))
      return
    }

    if (compareProducts.length >= 3) {
      setMessage('En fazla 3 ürün karşılaştırabilirsin.')
      return
    }

    setCompareProducts((previous) => [...previous, id])

    try {
      const result = await apiCompare(id)
      setComparisonData((previous) => ({
        ...previous,
        [id]: result.listings
      }))
    } catch {
      setMessage('Fiyat karşılaştırması alınamadı.')
    }
  }

  const openProduct = async (product: Product) => {
    setSelectedProduct(product)
    setLoadingDetail(true)
    setProductDetail(null)
    setHistory([])

    try {
      const [detailResult, historyResult] = await Promise.all([
        apiDetail(product.id),
        apiHistory(product.id, 30)
      ])

      setProductDetail(detailResult)
      setHistory(historyResult)
    } catch {
      setMessage('Ürün detayları yüklenemedi.')
    } finally {
      setLoadingDetail(false)
    }
  }

  const createPriceAlert = async () => {
    if (!selectedProduct || !targetPrice || Number(targetPrice) <= 0) return

    try {
      const result = await apiCreateAlert(
        selectedProduct.id,
        Number(targetPrice).toFixed(2)
      )

      setAlerts((previous) => [...previous, result])
      setPriceAlertCreated(true)
      setTargetPrice('')
      setMessage('Fiyat alarmı oluşturuldu.')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Alarm oluşturulamadı.')
    }
  }

  const removeMyAlert = async (id: number) => {
    try {
      await apiRemoveAlert(id)
      setAlerts((previous) => previous.filter((alert) => alert.id !== id))
    } catch {
      setMessage('Alarm silinemedi.')
    }
  }

  const handleCreateOrder = async (product: Product) => {
    try {
      let listings = productDetail?.listings

      if (!listings) {
        const detailResult = await apiDetail(product.id)
        listings = detailResult.listings
      }

      const availableListing = (listings ?? []).find(
        (item: Listing) =>
          item.available &&
          item.in_stock &&
          item.is_active &&
          item.current_price !== null
      )

      if (!availableListing) {
        setMessage('Bu ürün için satın alınabilir mağaza bulunamadı.')
        return
      }

      await apiCheckout([
        {
          listing_id: availableListing.listing_id,
          quantity: 1
        }
      ])

      const updatedOrders = await apiOrders()
      setOrders(updatedOrders)
      setSelectedProduct(null)
      setActivePage('Siparişlerim')
      setMessage('Sipariş başarıyla oluşturuldu.')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Sipariş oluşturulamadı.')
    }
  }

  const handleLiveSearch = async () => {
    const q = search.trim()
    if (q.length < 2) {
      setMessage('Canlı arama için en az 2 karakter gir (örn: iPhone 16 128 GB).')
      return
    }
    setLiveLoading(true)
    setLiveNote('')
    setLiveResults([])
    try {
      const data = await apiLiveSearch(q)
      const ranked = data?.price_analysis?.ranked_products ?? []
      if (ranked.length > 0) {
        setLiveResults(ranked)
        setLiveNote(`Tam eşleşen ${ranked.length} mağaza ilanı (en ucuzdan pahalıya)`)
      } else {
        const fallback = (data?.matching_results?.uncertain ?? [])
          .map((item: any) => item.product)
          .filter((p: any) => p?.normalized_price > 0)
          .sort((a: any, b: any) => a.normalized_price - b.normalized_price)
        setLiveResults(fallback)
        setLiveNote(
          fallback.length > 0
            ? `Yakın eşleşen ${fallback.length} mağaza ilanı (en ucuzdan pahalıya)`
            : 'Canlı mağaza sonucu bulunamadı.'
        )
      }
    } catch (error) {
      setLiveNote(
        error instanceof Error ? error.message : 'Canlı arama başarısız.'
      )
    } finally {
      setLiveLoading(false)
    }
  }

  const handleSaveSettings = (event: FormEvent) => {
    event.preventDefault()
    localStorage.setItem('userProfile', JSON.stringify(userProfile))
    setSettingsSaved(true)
    window.setTimeout(() => setSettingsSaved(false), 3000)
  }

  const handleLogout = async () => {
    const { logout } = await import('./client')
    logout()
    onLogout()
  }

  const comparisonProducts = products.filter((product) =>
    compareProducts.includes(product.id)
  )

  return (
    <div className="dashboard">
      <aside className="sidebar">
        <div className="dashboard-logo">
          <span>P</span>
          Price<span>Wise</span>
        </div>

        <p className="menu-label">MENÜ</p>

        <nav className="sidebar-menu">
          {menuItems.map((item) => (
            <button
              key={item.name}
              className={activePage === item.name ? 'active' : ''}
              onClick={() => {
                setActivePage(item.name)
                setSelectedProduct(null)
              }}
            >
              <span>{item.icon}</span>
              {item.name}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <button onClick={handleLogout}>↪ Çıkış Yap</button>
        </div>
      </aside>

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>{selectedProduct ? 'Ürün Detayı' : activePage}</h1>
            <p>PriceWise kullanıcı paneline hoş geldin.</p>
          </div>

          <div className="user-profile">
            <div className="user-avatar">
              {userProfile.fullName.charAt(0).toUpperCase()}
            </div>
            <div>
              <strong>{userProfile.fullName}</strong>
              <p>Standart Üye</p>
            </div>
          </div>
        </header>

        {message && (
          <div className="price-alert-success">
            {message}
            <button onClick={() => setMessage('')}>×</button>
          </div>
        )}

        {notifications.length > 0 && (
          <div className="content-card">
            <h3>Canlı Bildirimler</h3>
            {notifications.slice(0, 3).map((item, index) => (
              <p key={index}>🔔 {item}</p>
            ))}
          </div>
        )}

        {selectedProduct ? (
          <section className="product-detail">
            <button
              className="detail-back-button"
              onClick={() => setSelectedProduct(null)}
            >
              ← Ürünlere Geri Dön
            </button>

            <div className="detail-card">
              <div className="detail-image">
                {selectedProduct.image ? (
                  <img src={selectedProduct.image} alt={selectedProduct.name} />
                ) : (
                  'Ürün'
                )}
              </div>

              <div className="detail-info">
                <span className="product-category">{selectedProduct.category}</span>
                <h2>{selectedProduct.name}</h2>
                <p>{selectedProduct.description}</p>
                <div className="detail-price">
                  {formatPrice(selectedProduct.price)}
                </div>

                <div className="detail-store">
                  <span>En Uygun Mağaza</span>
                  <strong>{selectedProduct.store ?? 'Mağaza bilgisi yok'}</strong>
                </div>

                <div className="detail-actions">
                  <button onClick={() => toggleFollow(selectedProduct.id)}>
                    {followedProducts.includes(selectedProduct.id)
                      ? '♥ Takipten Çıkar'
                      : '♡ Takip Et'}
                  </button>
                  <button onClick={() => toggleCompare(selectedProduct.id)}>
                    {compareProducts.includes(selectedProduct.id)
                      ? 'Seçimi Kaldır'
                      : '⇄ Karşılaştırmaya Ekle'}
                  </button>
                  <button onClick={() => handleCreateOrder(selectedProduct)}>
                    Sipariş Ver
                  </button>
                </div>
              </div>
            </div>

            {loadingDetail ? (
              <p>Ürün bilgileri yükleniyor...</p>
            ) : (
              <div className="price-history-card">
                <div className="price-history-header">
                  <div>
                    <h3>Mağaza Fiyatları</h3>
                    <p>Ürünün mağazalardaki güncel fiyatları.</p>
                  </div>
                  <span>Fiyat Karşılaştırma</span>
                </div>

                {productDetail?.listings.map((listing) => (
                  <div className="comparison-item" key={listing.listing_id}>
                    <div className="comparison-product-info">
                      <strong>{listing.store}</strong>
                      <p>{listing.in_stock ? 'Stokta' : 'Stokta yok'}</p>
                    </div>
                    <div className="comparison-product-price">
                      <strong>{formatPrice(listing.current_price)}</strong>
                      {listing.url && (
                        <a href={listing.url} target="_blank" rel="noreferrer">
                          Mağazaya Git →
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="price-history-card">
              <div className="price-history-header">
                <div>
                  <h3>Fiyat Geçmişi</h3>
                  <p>Son 30 günlük fiyat kayıtları.</p>
                </div>
                <span>Fiyat Takibi</span>
              </div>

              {history.length > 0 ? (
                history.map((point, index) => (
                  <div className="comparison-item" key={`${point.listing_id}-${index}`}>
                    <div className="comparison-product-info">
                      <strong>{point.store}</strong>
                      <p>{formatDate(point.recorded_at)}</p>
                    </div>
                    <div className="comparison-product-price">
                      <strong>{formatPrice(point.price)}</strong>
                    </div>
                  </div>
                ))
              ) : (
                <div className="price-history-empty">
                  <span>↗</span>
                  <h4>Henüz fiyat geçmişi verisi yok</h4>
                  <p>Yeni fiyat kayıtları geldiğinde burada görüntülenecek.</p>
                </div>
              )}
            </div>

            <div className="price-alert-card">
              <div className="price-alert-header">
                <div>
                  <h3>Fiyat Alarmı</h3>
                  <p>Ürün istediğin fiyata düştüğünde haberdar ol.</p>
                </div>
                <span>♧</span>
              </div>

              <div className="price-alert-form">
                <label>Hedef Fiyatın (TL)</label>
                <input
                  type="number"
                  min="1"
                  placeholder="Örn. 45000"
                  value={targetPrice}
                  onChange={(event) => {
                    setTargetPrice(event.target.value)
                    setPriceAlertCreated(false)
                  }}
                />
                <button
                  disabled={!targetPrice || Number(targetPrice) <= 0}
                  onClick={createPriceAlert}
                >
                  Fiyat Alarmı Oluştur
                </button>
              </div>

              {priceAlertCreated && (
                <p className="price-alert-success">✓ Fiyat alarmı oluşturuldu.</p>
              )}
            </div>
          </section>
        ) : (
          <>
            {activePage === 'Genel Bakış' && (
              <>
                <section className="welcome-banner">
                  <div>
                    <span>PRICEWISE PANEL</span>
                    <h2>Alışverişte akıllı kararlar ver.</h2>
                    <p>Ürünleri keşfet, fiyatları karşılaştır ve tasarruf et.</p>
                  </div>
                  <div className="welcome-icon">✦</div>
                </section>

                <section className="dashboard-stats">
                  <div className="stat-card">
                    <span>⌕</span>
                    <p>Toplam Ürün</p>
                    <h2>{products.length}</h2>
                    <small>Backend ürünleri</small>
                  </div>
                  <div className="stat-card">
                    <span>♡</span>
                    <p>Takip Edilen Ürün</p>
                    <h2>{followedProducts.length}</h2>
                    <small>Takip listen</small>
                  </div>
                  <div className="stat-card">
                    <span>⇄</span>
                    <p>Karşılaştırma</p>
                    <h2>{compareProducts.length}</h2>
                    <small>Seçilen ürünler</small>
                  </div>
                  <div className="stat-card">
                    <span>₺</span>
                    <p>Aktif Fiyat Alarmı</p>
                    <h2>{alerts.filter((item) => !item.is_triggered).length}</h2>
                    <small>Alarm sayısı</small>
                  </div>
                </section>

                <section className="dashboard-content">
                  <div className="content-card">
                    <h3>Hızlı Başlangıç</h3>
                    <div className="empty-state">
                      <span>✦</span>
                      <h3>Ürünleri keşfetmeye başla</h3>
                      <p>İlgilendiğin ürünleri ara ve fiyatlarını incele.</p>
                      <button onClick={() => setActivePage('Ürün Arama')}>
                        Ürün Ara
                      </button>
                    </div>
                  </div>
                  <div className="content-card">
                    <h3>Canlı Bildirimler</h3>
                    {notifications.length ? (
                      notifications.slice(0, 3).map((item, index) => (
                        <p key={index}>🔔 {item}</p>
                      ))
                    ) : (
                      <p>Henüz yeni bildirimin yok.</p>
                    )}
                  </div>
                </section>
              </>
            )}

            {(activePage === 'Ürün Arama' ||
              activePage === 'Takip Ettiğim Ürünler' ||
              activePage === 'Fiyat Karşılaştırma') && (
              <section className="product-section">
                {loadingProducts && <p>Ürünler yükleniyor...</p>}
                {productError && <p style={{ color: 'red' }}>{productError}</p>}

                {activePage === 'Takip Ettiğim Ürünler' && (
                  <div className="tracked-header">
                    <div>
                      <h2>Takip Listem</h2>
                      <p>Fiyatlarını takip ettiğin ürünleri burada görebilirsin.</p>
                    </div>
                    <span>{followedProducts.length} Ürün</span>
                  </div>
                )}

                <div className="product-toolbar">
                  <input
                    type="text"
                    placeholder="Ürün ara... (Canlı için örn: iPhone 16 128 GB)"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                  />

                  {activePage === 'Ürün Arama' && (
                    <button
                      type="button"
                      disabled={liveLoading}
                      onClick={handleLiveSearch}
                    >
                      {liveLoading ? 'Aranıyor...' : 'Canlı Mağaza Ara'}
                    </button>
                  )}

                  <select
                    value={selectedCategory}
                    onChange={(event) => setSelectedCategory(event.target.value)}
                  >
                    <option value="Tümü">Tüm Kategoriler</option>
                    {categories.map((category) => (
                      <option key={category.id} value={category.name}>
                        {category.name}
                      </option>
                    ))}
                  </select>

                  <select
                    value={sortOption}
                    onChange={(event) => setSortOption(event.target.value)}
                  >
                    <option value="default">Varsayılan Sıralama</option>
                    <option value="low">En Düşük Fiyat</option>
                    <option value="high">En Yüksek Fiyat</option>
                    <option value="name">Ürün Adına Göre</option>
                  </select>
                </div>

                {activePage === 'Ürün Arama' && (liveNote || liveResults.length > 0) && (
                  <div className="price-history-card">
                    <div className="price-history-header">
                      <div>
                        <h3>Canlı Mağaza Sonuçları (SerpApi)</h3>
                        <p>{liveNote}</p>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setLiveResults([])
                          setLiveNote('')
                        }}
                      >
                        Temizle
                      </button>
                    </div>
                    {liveResults.map((item, index) => (
                      <div className="comparison-item" key={`${item.store}-${index}`}>
                        <div className="comparison-product-info">
                          <strong>{item.name}</strong>
                          <p>{item.store}</p>
                        </div>
                        <div className="comparison-product-price">
                          <strong>{formatPrice(item.normalized_price)}</strong>
                          {item.url && (
                            <a href={item.url} target="_blank" rel="noreferrer">
                              Mağazaya Git →
                            </a>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {activePage === 'Fiyat Karşılaştırma' && (
                  <div className="comparison-panel">
                    <div className="comparison-header">
                      <div>
                        <h2>Ürün Karşılaştırması</h2>
                        <p>Seçtiğin ürünlerin fiyatlarını karşılaştır.</p>
                      </div>
                      <span>{compareProducts.length}/3 Ürün</span>
                    </div>

                    {comparisonProducts.length > 0 ? (
                      <div className="comparison-list">
                        {comparisonProducts.map((product) => (
                          <div className="comparison-item" key={product.id}>
                            <div className="comparison-product-image">
                              {product.image ? (
                                <img src={product.image} alt={product.name} />
                              ) : (
                                'Ürün'
                              )}
                            </div>
                            <div className="comparison-product-info">
                              <strong>{product.name}</strong>
                              <p>{product.category}</p>
                              {comparisonData[product.id]?.map((listing) => (
                                <p key={listing.listing_id}>
                                  {listing.store}: {formatPrice(listing.current_price)}
                                </p>
                              ))}
                            </div>
                            <div className="comparison-product-price">
                              <strong>{formatPrice(product.price)}</strong>
                              <button onClick={() => toggleCompare(product.id)}>
                                Kaldır
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="empty-state">
                        <span>⇄</span>
                        <h3>Henüz ürün seçmedin</h3>
                        <p>Ürün Arama sayfasından ürün ekleyebilirsin.</p>
                        <button onClick={() => setActivePage('Ürün Arama')}>
                          Ürünleri Keşfet
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {(activePage === 'Ürün Arama' ||
                  activePage === 'Takip Ettiğim Ürünler') && (
                  <>
                    <div className="product-grid">
                      {sortedProducts.map((product) => (
                        <article className="product-card" key={product.id}>
                          <div className="product-image">
                            {product.image ? (
                              <img src={product.image} alt={product.name} />
                            ) : (
                              'Ürün'
                            )}
                          </div>
                          <span className="product-category">{product.category}</span>
                          <h3>{product.name}</h3>
                          <p className="product-store">{product.store ?? 'Mağaza bilgisi yok'}</p>
                          <strong className="product-price">
                            {formatPrice(product.price)}
                          </strong>

                          <div className="product-actions">
                            <button onClick={() => toggleFollow(product.id)}>
                              {followedProducts.includes(product.id)
                                ? '♥ Takipten Çıkar'
                                : '♡ Takip Et'}
                            </button>
                            <button onClick={() => toggleCompare(product.id)}>
                              {compareProducts.includes(product.id)
                                ? 'Seçimi Kaldır'
                                : 'Karşılaştır'}
                            </button>
                          </div>

                          <button
                            className="detail-open-button"
                            onClick={() => openProduct(product)}
                          >
                            Detayları Gör →
                          </button>
                        </article>
                      ))}
                    </div>

                    {!loadingProducts && sortedProducts.length === 0 && (
                      <div className="empty-state">
                        <span>⌕</span>
                        <h3>Ürün bulunamadı</h3>
                        <p>Arama kelimeni veya kategoriyi değiştirebilirsin.</p>
                      </div>
                    )}
                  </>
                )}
              </section>
            )}

            {activePage === 'Siparişlerim' && (
              <section className="content-card">
                <h3>Siparişlerim</h3>

                <button onClick={() => download()}>
                  Siparişleri CSV Olarak İndir
                </button>

                {orders.length > 0 ? (
                  orders.map((order) => (
                    <div key={order.id} className="comparison-item">
                      <div className="comparison-product-info">
                        <strong>Sipariş #{order.id}</strong>
                        <p>Sipariş Tarihi: {formatDate(order.created_at)}</p>
                        <p>Durum: {order.status}</p>
                        {order.items.map((item, index) => (
                          <p key={index}>
                            {item.product_name} · {item.store} · Adet: {item.quantity}
                          </p>
                        ))}
                      </div>
                      <div className="comparison-product-price">
                        <strong>{formatPrice(order.total_amount)}</strong>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="empty-state">
                    <span>▤</span>
                    <h3>Henüz siparişin bulunmuyor</h3>
                    <p>Sipariş verdiğinde burada görüntülenecek.</p>
                  </div>
                )}
              </section>
            )}

            {activePage === 'Hesap Ayarları' && (
              <section className="content-card">
                <h3>Hesap Ayarları</h3>
                <form onSubmit={handleSaveSettings} className="settings-form">
                  <label htmlFor="fullName">Ad Soyad</label>
                  <input
                    id="fullName"
                    type="text"
                    value={userProfile.fullName}
                    onChange={(event) =>
                      setUserProfile({ ...userProfile, fullName: event.target.value })
                    }
                    required
                  />

                  <label htmlFor="email">E-posta</label>
                  <input
                    id="email"
                    type="email"
                    value={userProfile.email}
                    readOnly
                  />

                  <label htmlFor="phone">Telefon</label>
                  <input
                    id="phone"
                    type="tel"
                    value={userProfile.phone}
                    onChange={(event) =>
                      setUserProfile({ ...userProfile, phone: event.target.value })
                    }
                  />

                  <label>
                    <input
                      type="checkbox"
                      checked={userProfile.emailNotifications}
                      onChange={(event) =>
                        setUserProfile({
                          ...userProfile,
                          emailNotifications: event.target.checked
                        })
                      }
                    />
                    E-posta bildirimleri al
                  </label>

                  <label>
                    <input
                      type="checkbox"
                      checked={userProfile.priceDropAlerts}
                      onChange={(event) =>
                        setUserProfile({
                          ...userProfile,
                          priceDropAlerts: event.target.checked
                        })
                      }
                    />
                    Fiyat düşüşü bildirimleri al
                  </label>

                  <button type="submit">Değişiklikleri Kaydet</button>
                  {settingsSaved && <p>✓ Ayarlar kaydedildi.</p>}
                </form>
              </section>
            )}

            {activePage === 'Fiyat Alarmlarım' && (
              <section className="content-card">
                <h3>Fiyat Alarmlarım</h3>
                {alerts.map((alert) => (
                  <div className="comparison-item" key={alert.id}>
                    <div className="comparison-product-info">
                      <strong>{alert.product_name}</strong>
                      <p>Hedef: {formatPrice(alert.target_price)}</p>
                      <p>{alert.is_triggered ? 'Tetiklendi' : 'Bekliyor'}</p>
                    </div>
                    <button onClick={() => removeMyAlert(alert.id)}>Alarmı Sil</button>
                  </div>
                ))}
                {alerts.length === 0 && <p>Henüz fiyat alarmın bulunmuyor.</p>}
              </section>
            )}
          </>
        )}
      </main>
    </div>
  )
}

export default Dashboard
