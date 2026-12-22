import { useEffect, useMemo, useState, type FormEvent } from 'react'
import './Dashboard.css'
import {
  categories as apiCategories,
  search as apiSearch,
  liveSearch as apiLiveSearch,
  importLiveProduct as apiImportLiveProduct,
  detail as apiDetail,
  compare as apiCompare,
  history as apiHistory,
  alerts as apiAlerts,
  createAlert as apiCreateAlert,
  removeAlert as apiRemoveAlert,
  me as apiMe,
  updateMe as apiUpdateMe,
  updateListingPrice as apiUpdateListingPrice,
  logout as apiLogout,
  listen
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
  difference_pct?: string | number | null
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

type UserProfile = {
  fullName: string
  email: string
  role: 'user' | 'admin'
}

type Category = {
  id: number
  name: string
}

type LiveOfferItem = {
  name: string
  store: string
  normalized_price: number
  url: string
  image?: string
}

type LiveSummary = {
  minimum_price?: number
  average_price?: number
  savings_percentage?: number
  store_count?: number
}

function readStoredIds(key: string): number[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(key) || '[]')
    return Array.isArray(parsed)
      ? parsed.filter((id): id is number => typeof id === 'number')
      : []
  } catch {
    return []
  }
}

function Dashboard({ onLogout }: DashboardProps) {
  const [products, setProducts] = useState<Product[]>([])
  const [allProducts, setAllProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [loadingProducts, setLoadingProducts] = useState(true)
  const [productError, setProductError] = useState('')

  const [activePage, setActivePage] = useState('Genel Bakış')
  const [search, setSearch] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('Tümü')
  const [sortOption, setSortOption] = useState('default')
  const [minPrice, setMinPrice] = useState('')
  const [maxPrice, setMaxPrice] = useState('')

  const [followedProducts, setFollowedProducts] = useState<number[]>(() =>
    readStoredIds('followedProducts')
  )
  const [compareProducts, setCompareProducts] = useState<number[]>(() =>
    readStoredIds('compareProducts')
  )

  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null)
  const [productDetail, setProductDetail] = useState<ProductDetail | null>(null)
  const [history, setHistory] = useState<HistoryPoint[]>([])
  const [comparisonData, setComparisonData] = useState<Record<number, Listing[]>>({})
  const [loadingDetail, setLoadingDetail] = useState(false)

  const [alerts, setAlerts] = useState<PriceAlert[]>([])
  const [targetPrice, setTargetPrice] = useState('')
  const [priceAlertCreated, setPriceAlertCreated] = useState(false)

  const [notifications, setNotifications] = useState<string[]>([])
  const [message, setMessage] = useState<{ text: string; isError?: boolean } | null>(null)
  const showMessage = (text: string, isError = false) => setMessage({ text, isError })

  const [liveQuery, setLiveQuery] = useState('')
  const [liveResults, setLiveResults] = useState<LiveOfferItem[]>([])
  const [liveSummary, setLiveSummary] = useState<LiveSummary | null>(null)
  const [liveLoading, setLiveLoading] = useState(false)
  const [liveImporting, setLiveImporting] = useState(false)
  const [liveNote, setLiveNote] = useState('')

  const [userProfile, setUserProfile] = useState<UserProfile>({
    fullName: 'Kullanıcı',
    email: '',
    role: 'user'
  })
  const [savingSettings, setSavingSettings] = useState(false)
  const [settingsSaved, setSettingsSaved] = useState(false)
  const [settingsError, setSettingsError] = useState('')
  const [adminPrices, setAdminPrices] = useState<Record<number, string>>({})
  const [updatingListingId, setUpdatingListingId] = useState<number | null>(null)

  const menuItems = [
    { name: 'Genel Bakış', icon: '⌂' },
    { name: 'Ürün Arama', icon: '⌕' },
    { name: 'Fiyat Karşılaştırma', icon: '⇄' },
    { name: 'Takip Ettiğim Ürünler', icon: '♡' },
    { name: 'Fiyat Alarmlarım', icon: '🔔' },
    { name: 'Hesap Ayarları', icon: '⚙' }
  ]

  const formatPrice = (price: number | string | null | undefined) =>
    price === null || price === undefined
      ? 'Fiyat bilgisi yok'
      : Number(price).toLocaleString('tr-TR', {
          style: 'currency',
          currency: 'TRY',
          maximumFractionDigits: 2
        })

  const formatDate = (date: string) =>
    new Date(date).toLocaleDateString('tr-TR')

  const mapApiProduct = (item: any): Product => ({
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
  })

  const selectedCategoryId = useMemo(
    () => categories.find((item) => item.name === selectedCategory)?.id ?? null,
    [categories, selectedCategory]
  )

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

      if (selectedCategoryId !== null) {
        filters.category_id = String(selectedCategoryId)
      }
      if (minPrice.trim() !== '' && Number(minPrice) >= 0) {
        filters.min_price = minPrice.trim()
      }
      if (maxPrice.trim() !== '' && Number(maxPrice) >= 0) {
        filters.max_price = maxPrice.trim()
      }

      const result = await apiSearch(filters)
      const mapped = result.items.map(mapApiProduct)
      setProducts(mapped)
      if (
        !search.trim() &&
        selectedCategory === 'Tümü' &&
        !minPrice.trim() &&
        !maxPrice.trim()
      ) {
        setAllProducts(mapped)
      }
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

    apiAlerts()
      .then((data: PriceAlert[]) => {
        setAlerts(data)
        const triggered = data
          .filter((a) => a.is_triggered)
          .map(
            (a) =>
              `${a.product_name} hedef fiyatına (${formatPrice(a.target_price)}) ulaştı!`
          )
        if (triggered.length > 0) {
          setNotifications((prev) => Array.from(new Set([...triggered, ...prev])))
        }
      })
      .catch(() => setAlerts([]))

    apiMe()
      .then((user: any) => {
        setUserProfile({
          email: user.email,
          role: user.role === 'admin' ? 'admin' : 'user',
          fullName: user.full_name || user.email.split('@')[0]
        })
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    loadProducts()
  }, [search, selectedCategoryId, sortOption, minPrice, maxPrice])

  useEffect(() => {
    localStorage.setItem('followedProducts', JSON.stringify(followedProducts))
  }, [followedProducts])

  useEffect(() => {
    localStorage.setItem('compareProducts', JSON.stringify(compareProducts))
  }, [compareProducts])

  // Yenileme sonrası localStorage'dan gelen karşılaştırma ürünlerinin mağaza fiyatlarını çek.
  useEffect(() => {
    const missingIds = compareProducts.filter((id) => !comparisonData[id])
    if (missingIds.length === 0) return

    missingIds.forEach((id) => {
      apiCompare(id)
        .then((result) => {
          setComparisonData((previous) => ({
            ...previous,
            [id]: result.listings
          }))
        })
        .catch(() => {})
    })
  }, [compareProducts])

  // Canlı fiyat alarmı bildirimleri.
  useEffect(() => {
    const socket = listen((data: any) => {
      if (data?.type === 'ready') return
      const notification = data?.product_name
        ? `${data.product_name}: ${formatPrice(data.current_price)} (Hedef: ${formatPrice(data.target_price)})`
        : data?.message || 'Yeni fiyat bildirimi geldi.'

      setNotifications((previous) => [notification, ...previous])
      apiAlerts()
        .then((updated: PriceAlert[]) => setAlerts(updated))
        .catch(() => {})
      loadProducts()
    })

    return () => socket.close()
  }, [])

  const filteredProducts = useMemo(() => {
    const source = activePage === 'Takip Ettiğim Ürünler' ? allProducts : products
    return source.filter((product) => {
      if (activePage === 'Takip Ettiğim Ürünler') {
        if (!followedProducts.includes(product.id)) return false
        if (
          search.trim() &&
          !product.name.toLowerCase().includes(search.trim().toLowerCase())
        ) {
          return false
        }
        if (
          selectedCategory !== 'Tümü' &&
          product.category !== selectedCategory
        ) {
          return false
        }
      }
      return true
    })
  }, [products, allProducts, activePage, followedProducts, search, selectedCategory])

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
      showMessage('En fazla 3 ürün karşılaştırabilirsin.', true)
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
      showMessage('Fiyat karşılaştırması alınamadı.', true)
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
      setSelectedProduct(mapApiProduct(detailResult))
      setHistory(historyResult)
    } catch {
      showMessage('Ürün detayları yüklenemedi.', true)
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
      showMessage('Fiyat alarmı oluşturuldu.')
    } catch (error) {
      showMessage(error instanceof Error ? error.message : 'Alarm oluşturulamadı.', true)
    }
  }

  const removeMyAlert = async (id: number) => {
    try {
      await apiRemoveAlert(id)
      setAlerts((previous) => previous.filter((alert) => alert.id !== id))
    } catch {
      showMessage('Alarm silinemedi.', true)
    }
  }

  const handleLiveSearch = async () => {
    const q = search.trim()
    if (q.length < 2) {
      showMessage('Canlı arama için en az 2 karakter gir (örn: iPhone 16 128 GB).', true)
      return
    }
    setLiveLoading(true)
    setLiveNote('')
    setLiveResults([])
    setLiveSummary(null)
    setLiveQuery(q)
    try {
      const data = await apiLiveSearch(q)
      const analysis = data?.price_analysis
      const ranked: LiveOfferItem[] = analysis?.ranked_products ?? []
      if (ranked.length > 0) {
        setLiveResults(ranked)
        setLiveSummary({
          minimum_price: analysis.minimum_price,
          average_price: analysis.average_price,
          savings_percentage: analysis.savings_percentage,
          store_count: analysis.store_count
        })
        setLiveNote(`Tam eşleşen ${ranked.length} mağaza ilanı (en ucuzdan pahalıya)`)
      } else {
        const fallback: LiveOfferItem[] = (data?.matching_results?.uncertain ?? [])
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

  const handleImportLive = async (singleItem?: LiveOfferItem) => {
    const sourceItems = singleItem ? [singleItem] : liveResults
    const validOffers = sourceItems
      .filter((item) => item.url && item.url.startsWith('http') && item.normalized_price > 0)
      .slice(0, 15)

    if (validOffers.length === 0) {
      showMessage('Kataloğa eklenecek geçerli mağaza bağlantısı bulunamadı.', true)
      return
    }

    setLiveImporting(true)
    try {
      const firstImage = validOffers.find((o) => o.image?.startsWith('http'))?.image ?? null
      const category = categories.find((c) => c.name === selectedCategory)
      const productName = singleItem ? singleItem.name : liveQuery || validOffers[0].name
      const created = await apiImportLiveProduct({
        name: productName,
        category_id: category?.id ?? categories[0]?.id ?? 1,
        brand: productName.split(' ')[0] || '',
        image_url: firstImage,
        offers: validOffers.map((item) => ({
          store: item.store,
          price: Number(item.normalized_price).toFixed(2),
          url: item.url
        }))
      })

      const product = mapApiProduct(created)
      setAllProducts((previous) => {
        const rest = previous.filter((item) => item.id !== product.id)
        return [...rest, product]
      })
      setProducts((previous) => {
        const rest = previous.filter((item) => item.id !== product.id)
        return [...rest, product]
      })
      setSearch('')
      setFollowedProducts((previous) =>
        previous.includes(product.id) ? previous : [...previous, product.id]
      )
      showMessage(`"${product.name}" kataloğa ve takip listene eklendi.`)
      await openProduct(product)
    } catch (error) {
      showMessage(
        error instanceof Error ? error.message : 'Ürün kataloğa eklenemedi.',
        true
      )
    } finally {
      setLiveImporting(false)
    }
  }

  const handleSaveSettings = async (event: FormEvent) => {
    event.preventDefault()
    const trimmed = userProfile.fullName.trim()
    if (!trimmed) return

    setSavingSettings(true)
    setSettingsError('')
    setSettingsSaved(false)
    try {
      const updated = await apiUpdateMe(trimmed)
      setUserProfile((previous) => ({
        ...previous,
        fullName: updated.full_name || trimmed
      }))
      setSettingsSaved(true)
      window.setTimeout(() => setSettingsSaved(false), 3000)
    } catch (error) {
      setSettingsError(
        error instanceof Error ? error.message : 'Profil güncellenemedi.'
      )
    } finally {
      setSavingSettings(false)
    }
  }

  const handleAdminPriceUpdate = async (listingId: number) => {
    const raw = adminPrices[listingId]?.trim()
    if (!raw || Number(raw) <= 0 || !selectedProduct) return
    setUpdatingListingId(listingId)
    try {
      await apiUpdateListingPrice(listingId, Number(raw).toFixed(2))
      showMessage(`Fiyat ${formatPrice(raw)} olarak güncellendi ve alarmlar kontrol edildi.`)
      setAdminPrices((prev) => ({ ...prev, [listingId]: '' }))
      const [detailResult, historyResult] = await Promise.all([
        apiDetail(selectedProduct.id),
        apiHistory(selectedProduct.id, 30)
      ])
      setProductDetail(detailResult)
      setSelectedProduct(mapApiProduct(detailResult))
      setHistory(historyResult)
      loadProducts()
      apiAlerts()
        .then((updated: PriceAlert[]) => setAlerts(updated))
        .catch(() => {})
    } catch (error) {
      showMessage(
        error instanceof Error ? error.message : 'Fiyat güncellenemedi.',
        true
      )
    } finally {
      setUpdatingListingId(null)
    }
  }

  const handleLogout = () => {
    apiLogout()
    localStorage.removeItem('followedProducts')
    localStorage.removeItem('compareProducts')
    localStorage.removeItem('userProfile')
    onLogout()
  }

  const comparisonProducts = allProducts.filter((product) =>
    compareProducts.includes(product.id)
  )

  const roleLabel = userProfile.role === 'admin' ? 'Yönetici' : 'Standart Üye'
  const specLabels: Record<string, string> = {
    warranty_months: 'Garanti (Ay)',
    source: 'Kaynak',
    storage: 'Depolama',
    ram: 'RAM',
    color: 'Renk'
  }
  const specEntries = Object.entries(productDetail?.specs ?? {})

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
              type="button"
              className={activePage === item.name ? 'active' : ''}
              onClick={() => {
                setActivePage(item.name)
                setSelectedProduct(null)
                setMessage(null)
                setProductError('')
                if (item.name !== 'Ürün Arama') {
                  setSearch('')
                  setSelectedCategory('Tümü')
                  setMinPrice('')
                  setMaxPrice('')
                }
              }}
            >
              <span>{item.icon}</span>
              {item.name}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <button type="button" onClick={handleLogout}>
            ↪ Çıkış Yap
          </button>
        </div>
      </aside>

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>{selectedProduct ? 'Ürün Detayı' : activePage}</h1>
            <p>PriceWise fiyat karşılaştırma ve takip paneli.</p>
          </div>

          <div className="user-profile">
            <div className="user-avatar">
              {(userProfile.fullName || 'K').charAt(0).toUpperCase()}
            </div>
            <div>
              <strong>{userProfile.fullName}</strong>
              <p>{roleLabel}</p>
            </div>
          </div>
        </header>

        {message && (
          <div
            className={
              message.isError
                ? 'toast-banner error'
                : 'price-alert-success toast-banner'
            }
          >
            <span>{message.text}</span>
            <button type="button" onClick={() => setMessage(null)}>
              ×
            </button>
          </div>
        )}

        {notifications.length > 0 && (
          <div className="content-card notifications-banner">
            <h3>Canlı Bildirimler</h3>
            {notifications.slice(0, 3).map((item, index) => (
              <p key={index}>🔔 {item}</p>
            ))}
          </div>
        )}

        {selectedProduct ? (
          <section className="product-detail">
            <button
              type="button"
              className="detail-back-button"
              onClick={() => setSelectedProduct(null)}
            >
              ← Geri Dön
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

                {specEntries.length > 0 && (
                  <div className="specs-list">
                    {specEntries.map(([key, value]) => (
                      <span className="spec-chip" key={key}>
                        <strong>{specLabels[key] ?? key}:</strong> {String(value)}
                      </span>
                    ))}
                  </div>
                )}

                <div className="detail-store">
                  <span>En Uygun Mağaza</span>
                  <strong>{selectedProduct.store ?? 'Mağaza bilgisi yok'}</strong>
                </div>

                <div className="detail-actions">
                  <button
                    type="button"
                    onClick={() => toggleFollow(selectedProduct.id)}
                  >
                    {followedProducts.includes(selectedProduct.id)
                      ? '♥ Takipten Çıkar'
                      : '♡ Takip Et'}
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleCompare(selectedProduct.id)}
                  >
                    {compareProducts.includes(selectedProduct.id)
                      ? 'Seçimi Kaldır'
                      : '⇄ Karşılaştırmaya Ekle'}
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
                    <p>Ürünün mağazalardaki güncel fiyatları ve en ucuza göre farkı.</p>
                  </div>
                  <span>Fiyat Karşılaştırma</span>
                </div>

                {productDetail?.listings.map((listing) => {
                  const diff =
                    listing.difference_pct !== undefined &&
                    listing.difference_pct !== null
                      ? Number(listing.difference_pct)
                      : null

                  return (
                    <div className="comparison-item" key={listing.listing_id}>
                      <div className="comparison-product-info">
                        <strong>{listing.store}</strong>
                        <p>{listing.in_stock ? 'Stokta' : 'Stokta yok'}</p>
                        {listing.available && diff !== null && (
                          <span
                            className={
                              diff === 0 ? 'cheapest-badge' : 'price-diff-badge'
                            }
                          >
                            {diff === 0 ? 'En Ucuz' : `+%${diff.toFixed(1)}`}
                          </span>
                        )}
                      </div>
                      <div className="comparison-product-price">
                        <strong>{formatPrice(listing.current_price)}</strong>
                        {listing.url && (
                          <a href={listing.url} target="_blank" rel="noreferrer">
                            Mağazaya Git →
                          </a>
                        )}
                        {userProfile.role === 'admin' && (
                          <div className="admin-price-control">
                            <input
                              type="number"
                              min="1"
                              step="0.01"
                              placeholder="Yeni fiyat (TL)"
                              value={adminPrices[listing.listing_id] ?? ''}
                              onChange={(event) =>
                                setAdminPrices((prev) => ({
                                  ...prev,
                                  [listing.listing_id]: event.target.value
                                }))
                              }
                            />
                            <button
                              type="button"
                              disabled={
                                updatingListingId === listing.listing_id ||
                                !adminPrices[listing.listing_id] ||
                                Number(adminPrices[listing.listing_id]) <= 0
                              }
                              onClick={() => handleAdminPriceUpdate(listing.listing_id)}
                            >
                              {updatingListingId === listing.listing_id
                                ? '...'
                                : 'Fiyat Güncelle'}
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  )
                })}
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
                  <div
                    className="comparison-item"
                    key={`${point.listing_id}-${index}`}
                  >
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
                  <p>Ürün istediğin fiyata düştüğünde canlı bildirim al.</p>
                </div>
                <span>🔔</span>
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
                  type="button"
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
                    <h2>Alışverişte akıllı kararlar ver.</h2>
                    <p>
                      Katalogdaki ürünleri incele, canlı mağaza araması yap ve
                      hedef fiyat alarmı kur.
                    </p>
                  </div>
                  <div className="welcome-icon">✦</div>
                </section>

                <section className="dashboard-stats">
                  <div className="stat-card">
                    <span>⌕</span>
                    <p>Toplam Ürün</p>
                    <h2>{allProducts.length}</h2>
                    <small>Katalogdaki ürünler</small>
                  </div>
                  <div className="stat-card">
                    <span>♡</span>
                    <p>Takip Edilen</p>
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
                    <p>Aktif Alarm</p>
                    <h2>{alerts.filter((item) => !item.is_triggered).length}</h2>
                    <small>Bekleyen alarmlar</small>
                  </div>
                </section>

                <section className="dashboard-content">
                  <div className="content-card">
                    <h3>Hızlı Başlangıç</h3>
                    <div className="empty-state">
                      <span>✦</span>
                      <h3>Ürünleri keşfetmeye başla</h3>
                      <p>
                        Katalogda ara veya Canlı Mağaza Ara ile gerçek fiyatları
                        çekip takibe al.
                      </p>
                      <button
                        type="button"
                        onClick={() => setActivePage('Ürün Arama')}
                      >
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
                {productError && <p className="inline-error">{productError}</p>}

                {activePage === 'Takip Ettiğim Ürünler' && (
                  <div className="tracked-header">
                    <div>
                      <h2>Takip Listem</h2>
                      <p>Fiyatlarını takip ettiğin ürünleri burada görebilirsin.</p>
                    </div>
                    <span>{followedProducts.length} Ürün</span>
                  </div>
                )}

                {(activePage === 'Ürün Arama' ||
                  activePage === 'Takip Ettiğim Ürünler') && (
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
                        className="live-search-button"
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
                )}

                {activePage === 'Ürün Arama' && (
                  <div className="price-range-bar">
                    <input
                      type="number"
                      min="0"
                      placeholder="Min fiyat (TL)"
                      value={minPrice}
                      onChange={(event) => setMinPrice(event.target.value)}
                    />
                    <input
                      type="number"
                      min="0"
                      placeholder="Max fiyat (TL)"
                      value={maxPrice}
                      onChange={(event) => setMaxPrice(event.target.value)}
                    />
                    {(minPrice || maxPrice) && (
                      <button
                        type="button"
                        className="clear-filter-button"
                        onClick={() => {
                          setMinPrice('')
                          setMaxPrice('')
                        }}
                      >
                        Fiyat Filtresini Temizle
                      </button>
                    )}
                  </div>
                )}

                {activePage === 'Ürün Arama' &&
                  (liveNote || liveResults.length > 0) && (
                    <div className="price-history-card">
                      <div className="price-history-header">
                        <div>
                          <h3>Canlı Mağaza Sonuçları (SerpApi)</h3>
                          <p>{liveNote}</p>
                        </div>
                        <div className="live-action-group">
                          {liveResults.length > 0 && (
                            <button
                              type="button"
                              className="live-import-button"
                              disabled={liveImporting}
                              onClick={() => handleImportLive()}
                            >
                              {liveImporting
                                ? 'Ekleniyor...'
                                : '+ Tümünü Kataloğa Ekle'}
                            </button>
                          )}
                          <button
                            type="button"
                            className="clear-filter-button"
                            onClick={() => {
                              setLiveResults([])
                              setLiveSummary(null)
                              setLiveNote('')
                              setSearch('')
                            }}
                          >
                            Temizle
                          </button>
                        </div>
                      </div>

                      {liveSummary && (
                        <div className="live-summary-bar">
                          <span>
                            En Düşük:{' '}
                            <strong>{formatPrice(liveSummary.minimum_price)}</strong>
                          </span>
                          <span>
                            Ortalama:{' '}
                            <strong>{formatPrice(liveSummary.average_price)}</strong>
                          </span>
                          <span>
                            Mağaza: <strong>{liveSummary.store_count}</strong>
                          </span>
                          {liveSummary.savings_percentage !== undefined && (
                            <span className="cheapest-badge">
                              %{Number(liveSummary.savings_percentage).toFixed(1)}{' '}
                              tasarruf potansiyeli
                            </span>
                          )}
                        </div>
                      )}

                      {liveResults.map((item, index) => (
                        <div
                          className="comparison-item"
                          key={`${item.store}-${index}`}
                        >
                          <div className="comparison-product-info">
                            <strong>{item.name}</strong>
                            <p>{item.store}</p>
                          </div>
                          <div className="comparison-product-price">
                            <strong>{formatPrice(item.normalized_price)}</strong>
                            <div className="live-row-actions">
                              <button
                                type="button"
                                className="live-row-import-button"
                                disabled={liveImporting}
                                onClick={() => handleImportLive(item)}
                              >
                                + Takip Et
                              </button>
                              {item.url && (
                                <a
                                  href={item.url}
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  Mağazaya Git →
                                </a>
                              )}
                            </div>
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
                        <p>Seçtiğin ürünlerin mağaza fiyatlarını yan yana incele.</p>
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
                                  {listing.store}:{' '}
                                  {formatPrice(listing.current_price)}
                                  {!listing.in_stock
                                    ? ' (Stokta yok)'
                                    : listing.available &&
                                        listing.difference_pct !== undefined &&
                                        listing.difference_pct !== null
                                      ? Number(listing.difference_pct) === 0
                                        ? ' (En Ucuz)'
                                        : ` (+%${Number(listing.difference_pct).toFixed(1)})`
                                      : ''}
                                </p>
                              ))}
                            </div>
                            <div className="comparison-product-price">
                              <strong>{formatPrice(product.price)}</strong>
                              <button
                                type="button"
                                onClick={() => toggleCompare(product.id)}
                              >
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
                        <p>Ürün Arama sayfasından en fazla 3 ürün ekleyebilirsin.</p>
                        <button
                          type="button"
                          onClick={() => setActivePage('Ürün Arama')}
                        >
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
                          <span className="product-category">
                            {product.category}
                          </span>
                          <h3>{product.name}</h3>
                          <p className="product-store">
                            {product.store ?? 'Mağaza bilgisi yok'}
                          </p>
                          <strong className="product-price">
                            {formatPrice(product.price)}
                          </strong>

                          <div className="product-actions">
                            <button
                              type="button"
                              onClick={() => toggleFollow(product.id)}
                            >
                              {followedProducts.includes(product.id)
                                ? '♥ Takipten Çıkar'
                                : '♡ Takip Et'}
                            </button>
                            <button
                              type="button"
                              onClick={() => toggleCompare(product.id)}
                            >
                              {compareProducts.includes(product.id)
                                ? 'Seçimi Kaldır'
                                : 'Karşılaştır'}
                            </button>
                          </div>

                          <button
                            type="button"
                            className="detail-open-button"
                            onClick={() => openProduct(product)}
                          >
                            Detayları Gör →
                          </button>
                        </article>
                      ))}
                    </div>

                    {!loadingProducts &&
                      sortedProducts.length === 0 &&
                      liveResults.length === 0 &&
                      !liveNote && (
                      <div className="empty-state">
                        <span>⌕</span>
                        <h3>Ürün bulunamadı</h3>
                        <p>
                          Arama kelimeni, fiyat aralığını veya kategoriyi
                          değiştirebilirsin.
                        </p>
                      </div>
                    )}
                  </>
                )}
              </section>
            )}

            {activePage === 'Hesap Ayarları' && (
              <section className="settings-section">
                <h2>Hesap Ayarları</h2>
                <form onSubmit={handleSaveSettings} className="settings-form">
                  <div className="settings-field">
                    <label htmlFor="fullName">Ad Soyad</label>
                    <input
                      id="fullName"
                      type="text"
                      maxLength={120}
                      value={userProfile.fullName}
                      onChange={(event) =>
                        setUserProfile({
                          ...userProfile,
                          fullName: event.target.value
                        })
                      }
                      required
                    />
                  </div>

                  <div className="settings-field">
                    <label htmlFor="email">E-posta</label>
                    <input
                      id="email"
                      type="email"
                      value={userProfile.email}
                      readOnly
                    />
                  </div>

                  <div className="settings-field">
                    <label htmlFor="role">Hesap Rolü</label>
                    <input id="role" type="text" value={roleLabel} readOnly />
                  </div>

                  <button
                    type="submit"
                    className="settings-save-button"
                    disabled={savingSettings}
                  >
                    {savingSettings ? 'Kaydediliyor...' : 'Değişiklikleri Kaydet'}
                  </button>
                  {settingsSaved && (
                    <p className="settings-success">✓ Profil güncellendi.</p>
                  )}
                  {settingsError && (
                    <p className="inline-error">{settingsError}</p>
                  )}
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
                      <span
                        className={
                          alert.is_triggered
                            ? 'cheapest-badge'
                            : 'price-diff-badge'
                        }
                      >
                        {alert.is_triggered ? 'Tetiklendi' : 'Bekliyor'}
                      </span>
                    </div>
                    <div className="comparison-product-price">
                      <button
                        type="button"
                        onClick={() => removeMyAlert(alert.id)}
                      >
                        Alarmı Sil
                      </button>
                    </div>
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
