document.addEventListener("DOMContentLoaded", function () {
    var registerForm = document.querySelector("[data-register-form]");
    if (registerForm) {
        var usernameInput = registerForm.querySelector("[name='username'][data-username-check-url]");
        var usernameFeedback = registerForm.querySelector("[data-username-feedback]");
        var duplicateUsernameMessage = "该用户名已存在，请返回登录";

        function setUsernameError(message) {
            if (usernameFeedback) {
                usernameFeedback.textContent = message || "";
            }
            if (usernameInput) {
                usernameInput.classList.toggle("is-invalid", Boolean(message));
                usernameInput.dataset.usernameExists = message ? "true" : "false";
            }
        }

        if (usernameInput) {
            usernameInput.addEventListener("blur", function () {
                var username = usernameInput.value.trim();
                if (!username) {
                    setUsernameError("");
                    return;
                }
                var url = usernameInput.dataset.usernameCheckUrl + "?username=" + encodeURIComponent(username);
                fetch(url, { headers: { "Accept": "application/json" } })
                    .then(function (response) {
                        if (!response.ok) {
                            throw new Error("username check failed");
                        }
                        return response.json();
                    })
                    .then(function (data) {
                        setUsernameError(data.exists ? duplicateUsernameMessage : "");
                    })
                    .catch(function () {
                        setUsernameError("");
                    });
            });

            usernameInput.addEventListener("input", function () {
                setUsernameError("");
            });
        }

        registerForm.addEventListener("submit", function (event) {
            if (usernameInput && usernameInput.dataset.usernameExists === "true") {
                event.preventDefault();
                setUsernameError(duplicateUsernameMessage);
                usernameInput.focus();
            }
        });
    }

    document.querySelectorAll(".delete-form").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (!window.confirm("确认删除该记录吗？")) {
                event.preventDefault();
            }
        });
    });

    function closeCustomSelects(except) {
        document.querySelectorAll("[data-custom-select].open").forEach(function (select) {
            if (select === except) {
                return;
            }
            select.classList.remove("open");
            var trigger = select.querySelector(".filter-select-button");
            if (trigger) {
                trigger.setAttribute("aria-expanded", "false");
            }
        });
    }

    function getCustomSelectParts(select) {
        var trigger = select.querySelector(".filter-select-button");
        return {
            trigger: trigger,
            label: select.querySelector("[data-select-label]") || (trigger ? trigger.querySelector("span:first-child") : null),
            input: select.querySelector("input[type='hidden']"),
            menu: select.querySelector(".filter-dropdown-menu")
        };
    }

    function setCustomSelectDisabled(select, disabled, labelText) {
        var parts = getCustomSelectParts(select);
        select.classList.toggle("is-disabled", disabled);
        if (parts.trigger) {
            parts.trigger.disabled = disabled;
            parts.trigger.setAttribute("aria-expanded", "false");
        }
        if (parts.label && labelText) {
            parts.label.textContent = labelText;
        }
        if (disabled) {
            select.classList.remove("open");
        }
    }

    function setCustomSelectOptions(select, options, placeholder, disabled) {
        var parts = getCustomSelectParts(select);
        if (!parts.menu || !parts.input) {
            return;
        }
        parts.menu.innerHTML = "";
        parts.input.value = "";
        if (disabled) {
            var disabledOption = document.createElement("button");
            disabledOption.type = "button";
            disabledOption.disabled = true;
            disabledOption.textContent = placeholder;
            parts.menu.appendChild(disabledOption);
            setCustomSelectDisabled(select, true, placeholder);
            return;
        }

        var allOption = document.createElement("button");
        allOption.type = "button";
        allOption.dataset.value = "";
        allOption.className = "active";
        allOption.textContent = placeholder;
        parts.menu.appendChild(allOption);

        options.forEach(function (value) {
            var option = document.createElement("button");
            option.type = "button";
            option.dataset.value = value;
            option.textContent = value;
            parts.menu.appendChild(option);
        });
        setCustomSelectDisabled(select, false, placeholder);
    }

    function bindClickableCards(root) {
        (root || document).querySelectorAll("[data-card-link], .clickable-card[data-href]").forEach(function (card) {
            if (card.dataset.cardBound === "true") {
                return;
            }
            card.dataset.cardBound = "true";
            card.addEventListener("click", function (event) {
                if (event.target.closest("a, button, input, select, textarea, form, label")) {
                    return;
                }
                var href = card.dataset.cardLink || card.dataset.href;
                if (href) {
                    window.location.href = href;
                }
            });
        });
    }

    function bindFavoriteStops(root) {
        (root || document).querySelectorAll(".favorite-float-form, .favorite-float-btn").forEach(function (element) {
            if (element.dataset.favoriteStopBound === "true") {
                return;
            }
            element.dataset.favoriteStopBound = "true";
            element.addEventListener("click", function (event) {
                event.stopPropagation();
            });
        });
    }

    function bindSpotCardInteractions(root) {
        bindClickableCards(root);
        bindFavoriteStops(root);
    }

    document.querySelectorAll("[data-custom-select]").forEach(function (select) {
        var parts = getCustomSelectParts(select);

        if (!parts.trigger || !parts.input || !parts.menu) {
            return;
        }

        parts.trigger.addEventListener("click", function (event) {
            event.stopPropagation();
            if (parts.trigger.disabled) {
                return;
            }
            closeCustomSelects(select);
            select.classList.toggle("open");
            parts.trigger.setAttribute("aria-expanded", select.classList.contains("open") ? "true" : "false");
        });

        parts.menu.addEventListener("click", function (event) {
            var option = event.target.closest("button[data-value]");
            if (!option || option.disabled) {
                return;
            }
            event.stopPropagation();
            parts.input.value = option.dataset.value || "";
            if (parts.label) {
                parts.label.textContent = option.textContent.trim();
            }
            parts.menu.querySelectorAll("button[data-value]").forEach(function (item) {
                item.classList.toggle("active", item === option);
            });
            select.classList.remove("open");
            parts.trigger.setAttribute("aria-expanded", "false");
            select.dispatchEvent(new CustomEvent("custom-select:change", {
                bubbles: true,
                detail: {
                    value: parts.input.value,
                    label: option.textContent.trim()
                }
            }));
        });
    });

    var regionSelect = document.querySelector("[data-region-select]");
    var citySelect = document.querySelector("[data-city-select]");
    if (regionSelect && citySelect) {
        regionSelect.addEventListener("custom-select:change", function (event) {
            var region = event.detail.value || "";
            if (!region) {
                setCustomSelectOptions(citySelect, [], "请先选择地区", true);
                return;
            }
            setCustomSelectOptions(citySelect, [], "城市加载中", true);
            fetch("/api/cities?region=" + encodeURIComponent(region), {
                headers: { "Accept": "application/json" }
            })
                .then(function (response) {
                    if (!response.ok) {
                        throw new Error("city api failed");
                    }
                    return response.json();
                })
                .then(function (cities) {
                    setCustomSelectOptions(citySelect, Array.isArray(cities) ? cities : [], "全部城市", false);
                })
                .catch(function () {
                    setCustomSelectOptions(citySelect, [], "城市加载失败", true);
                });
        });
    }

    document.querySelectorAll("[data-auto-submit]").forEach(function (control) {
        control.addEventListener("change", function () {
            if (control.form) {
                control.form.submit();
            }
        });
    });

    document.querySelectorAll("[data-card-link], .clickable-card[data-href]").forEach(function (card) {
        card.addEventListener("click", function (event) {
            if (event.target.closest("a, button, input, select, textarea, form, label")) {
                return;
            }
            var href = card.dataset.cardLink || card.dataset.href;
            if (href) {
                window.location.href = href;
            }
        });
    });

    var descriptionWrapper = document.getElementById("spotDescriptionWrapper");
    var descriptionContent = document.getElementById("spotDescriptionContent");
    var descriptionToggleBtn = document.getElementById("descriptionToggleBtn");
    if (descriptionWrapper && descriptionContent && descriptionToggleBtn) {
        var descriptionResizeTimer = null;

        function getCollapsedDescriptionHeight() {
            var isMobile = window.matchMedia("(max-width: 767.98px)").matches;
            var attrValue = isMobile ? descriptionWrapper.dataset.mobileCollapsedHeight : descriptionWrapper.dataset.collapsedHeight;
            var fallbackHeight = isMobile ? 210 : 248;
            var parsedHeight = Number.parseInt(attrValue || "", 10);
            return Number.isFinite(parsedHeight) ? parsedHeight : fallbackHeight;
        }

        function updateDescriptionHeights() {
            var collapsedHeight = getCollapsedDescriptionHeight();
            descriptionWrapper.style.setProperty("--spot-description-collapsed-height", collapsedHeight + "px");
            descriptionWrapper.style.setProperty(
                "--spot-description-expanded-height",
                descriptionContent.scrollHeight + 4 + "px"
            );
            return collapsedHeight;
        }

        function setupDescriptionToggle() {
            var collapsedHeight = updateDescriptionHeights();
            var hasOverflow = descriptionContent.scrollHeight > collapsedHeight + 8;

            descriptionWrapper.classList.toggle("is-short", !hasOverflow);

            if (descriptionWrapper.classList.contains("expanded")) {
                descriptionWrapper.style.setProperty(
                    "--spot-description-expanded-height",
                    descriptionContent.scrollHeight + 4 + "px"
                );
            }

            if (!hasOverflow) {
                descriptionToggleBtn.hidden = true;
                descriptionWrapper.classList.remove("collapsed", "expanded");
                descriptionToggleBtn.textContent = "展开全文";
                descriptionToggleBtn.setAttribute("aria-expanded", "false");
                return;
            }

            descriptionToggleBtn.hidden = false;
            if (!descriptionWrapper.classList.contains("expanded")) {
                descriptionWrapper.classList.add("collapsed");
            }

            descriptionToggleBtn.textContent = descriptionWrapper.classList.contains("expanded") ? "收起" : "展开全文";
            descriptionToggleBtn.setAttribute(
                "aria-expanded",
                descriptionWrapper.classList.contains("expanded") ? "true" : "false"
            );
        }

        descriptionToggleBtn.addEventListener("click", function () {
            if (descriptionToggleBtn.hidden) {
                return;
            }
            updateDescriptionHeights();
            var shouldExpand = descriptionWrapper.classList.contains("collapsed");

            descriptionWrapper.classList.toggle("collapsed", !shouldExpand);
            descriptionWrapper.classList.toggle("expanded", shouldExpand);
            descriptionToggleBtn.textContent = shouldExpand ? "收起" : "展开全文";
            descriptionToggleBtn.setAttribute("aria-expanded", shouldExpand ? "true" : "false");
        });

        window.requestAnimationFrame(setupDescriptionToggle);
        window.addEventListener("load", setupDescriptionToggle);
        window.addEventListener("resize", function () {
            window.clearTimeout(descriptionResizeTimer);
            descriptionResizeTimer = window.setTimeout(setupDescriptionToggle, 120);
        });
    }

    var travelNoteWrapper = document.getElementById("travelNoteWrapper");
    var travelNoteContent = document.getElementById("travelNoteContent");
    var travelNoteToggleBtn = document.getElementById("travelNoteToggleBtn");
    if (travelNoteWrapper && travelNoteContent && travelNoteToggleBtn) {
        var travelNoteResizeTimer = null;

        function getCollapsedTravelNoteHeight() {
            var isMobile = window.matchMedia("(max-width: 767.98px)").matches;
            var attrValue = isMobile ? travelNoteWrapper.dataset.mobileCollapsedHeight : travelNoteWrapper.dataset.collapsedHeight;
            var fallbackHeight = isMobile ? 240 : 280;
            var parsedHeight = Number.parseInt(attrValue || "", 10);
            return Number.isFinite(parsedHeight) ? parsedHeight : fallbackHeight;
        }

        function updateTravelNoteHeights() {
            var collapsedHeight = getCollapsedTravelNoteHeight();
            travelNoteWrapper.style.setProperty("--travel-note-collapsed-height", collapsedHeight + "px");
            travelNoteWrapper.style.setProperty(
                "--travel-note-expanded-height",
                travelNoteContent.scrollHeight + 4 + "px"
            );
            return collapsedHeight;
        }

        function setupTravelNoteToggle() {
            var collapsedHeight = updateTravelNoteHeights();
            var hasOverflow = travelNoteContent.scrollHeight > collapsedHeight + 8;

            travelNoteWrapper.classList.toggle("is-short", !hasOverflow);

            if (travelNoteWrapper.classList.contains("expanded")) {
                travelNoteWrapper.style.setProperty(
                    "--travel-note-expanded-height",
                    travelNoteContent.scrollHeight + 4 + "px"
                );
            }

            if (!hasOverflow) {
                travelNoteToggleBtn.hidden = true;
                travelNoteWrapper.classList.remove("collapsed", "expanded");
                travelNoteToggleBtn.textContent = "展开全文";
                travelNoteToggleBtn.setAttribute("aria-expanded", "false");
                return;
            }

            travelNoteToggleBtn.hidden = false;
            if (!travelNoteWrapper.classList.contains("expanded")) {
                travelNoteWrapper.classList.add("collapsed");
            }

            travelNoteToggleBtn.textContent = travelNoteWrapper.classList.contains("expanded") ? "收起" : "展开全文";
            travelNoteToggleBtn.setAttribute(
                "aria-expanded",
                travelNoteWrapper.classList.contains("expanded") ? "true" : "false"
            );
        }

        travelNoteToggleBtn.addEventListener("click", function () {
            if (travelNoteToggleBtn.hidden) {
                return;
            }
            updateTravelNoteHeights();
            var shouldExpand = travelNoteWrapper.classList.contains("collapsed");

            travelNoteWrapper.classList.toggle("collapsed", !shouldExpand);
            travelNoteWrapper.classList.toggle("expanded", shouldExpand);
            travelNoteToggleBtn.textContent = shouldExpand ? "收起" : "展开全文";
            travelNoteToggleBtn.setAttribute("aria-expanded", shouldExpand ? "true" : "false");
        });

        window.requestAnimationFrame(setupTravelNoteToggle);
        window.addEventListener("load", setupTravelNoteToggle);
        window.addEventListener("resize", function () {
            window.clearTimeout(travelNoteResizeTimer);
            travelNoteResizeTimer = window.setTimeout(setupTravelNoteToggle, 120);
        });
    }

    document.querySelectorAll("[data-hero-carousel]").forEach(function (carousel) {
        var hero = document.getElementById("homeHero");
        var heroBg = document.getElementById("heroBgLayer");
        var slides = Array.from(carousel.querySelectorAll(".hero-slide"));
        var dots = Array.from(carousel.querySelectorAll("[data-carousel-dot]"));
        var prev = carousel.querySelector("[data-carousel-prev]");
        var next = carousel.querySelector("[data-carousel-next]");
        var defaultBg = (hero && hero.dataset.defaultBg) || "/static/images/default-spot.jpg";
        var currentIndex = 0;
        var timer = null;
        var bgChangeTimer = null;
        var bgRequestToken = 0;

        if (!slides.length || !heroBg) {
            return;
        }

        function normalizeIndex(index) {
            return (index + slides.length) % slides.length;
        }

        function getFinalBackgroundUrl(imageUrl) {
            return imageUrl && imageUrl.trim() ? imageUrl.trim() : defaultBg;
        }

        function toCssBackgroundUrl(imageUrl) {
            return 'url("' + imageUrl.replace(/\\/g, "\\\\").replace(/"/g, '\\"') + '")';
        }

        function applyHeroBackground(imageUrl) {
            if (heroBg.dataset.currentBg === imageUrl) {
                heroBg.classList.remove("is-changing");
                return;
            }

            window.clearTimeout(bgChangeTimer);
            heroBg.classList.add("is-changing");
            bgChangeTimer = window.setTimeout(function () {
                heroBg.style.backgroundImage = toCssBackgroundUrl(imageUrl);
                heroBg.dataset.currentBg = imageUrl;
                window.requestAnimationFrame(function () {
                    heroBg.classList.remove("is-changing");
                });
            }, 120);
        }

        function updateHeroBackground(imageUrl) {
            var finalUrl = getFinalBackgroundUrl(imageUrl);
            var requestToken = ++bgRequestToken;
            var preload = new Image();

            preload.onload = function () {
                if (requestToken === bgRequestToken) {
                    applyHeroBackground(finalUrl);
                }
            };

            preload.onerror = function () {
                if (requestToken !== bgRequestToken) {
                    return;
                }
                if (finalUrl !== defaultBg) {
                    updateHeroBackground(defaultBg);
                    return;
                }
                applyHeroBackground(defaultBg);
            };

            preload.src = finalUrl;
        }

        function updateCarousel(index) {
            currentIndex = normalizeIndex(index);
            slides.forEach(function (slide, slideIndex) {
                slide.classList.toggle("active", slideIndex === currentIndex);
            });
            dots.forEach(function (dot, dotIndex) {
                dot.classList.toggle("active", dotIndex === currentIndex);
            });
            updateHeroBackground(slides[currentIndex].dataset.bg);
        }

        slides.forEach(function (slide) {
            var slideImage = slide.querySelector("img");
            if (!slideImage) {
                return;
            }
            slideImage.addEventListener("error", function () {
                slide.dataset.bg = defaultBg;
                if (slide.classList.contains("active")) {
                    updateHeroBackground(defaultBg);
                }
            }, { once: true });
        });

        function startAutoPlay() {
            if (slides.length <= 1 || timer) {
                return;
            }
            timer = window.setInterval(function () {
                updateCarousel(currentIndex + 1);
            }, 4000);
        }

        function stopAutoPlay() {
            if (!timer) {
                return;
            }
            window.clearInterval(timer);
            timer = null;
        }

        if (prev) {
            prev.addEventListener("click", function (event) {
                event.stopPropagation();
                updateCarousel(currentIndex - 1);
                stopAutoPlay();
                startAutoPlay();
            });
        }

        if (next) {
            next.addEventListener("click", function (event) {
                event.stopPropagation();
                updateCarousel(currentIndex + 1);
                stopAutoPlay();
                startAutoPlay();
            });
        }

        dots.forEach(function (dot) {
            dot.addEventListener("click", function (event) {
                event.stopPropagation();
                updateCarousel(Number(dot.dataset.carouselDot || 0));
                stopAutoPlay();
                startAutoPlay();
            });
        });

        carousel.addEventListener("mouseenter", stopAutoPlay);
        carousel.addEventListener("mouseleave", startAutoPlay);
        var activeIndex = slides.findIndex(function (slide) {
            return slide.classList.contains("active");
        });
        updateCarousel(activeIndex >= 0 ? activeIndex : 0);
        startAutoPlay();
    });

    document.addEventListener("click", function () {
        closeCustomSelects();
    });

    document.querySelectorAll("[data-gallery]").forEach(function (gallery) {
        var mainImage = gallery.querySelector(".gallery-main-image");
        var galleryMain = gallery.querySelector(".gallery-main");
        var thumbs = Array.from(gallery.querySelectorAll(".gallery-thumb"));
        var dots = Array.from(gallery.querySelectorAll(".gallery-dot"));
        var prev = gallery.querySelector(".gallery-prev");
        var next = gallery.querySelector(".gallery-next");
        var photoButton = gallery.querySelector(".gallery-photo-btn");
        var images = thumbs.map(function (thumb) {
            return thumb.dataset.image;
        }).filter(Boolean);
        var currentIndex = 0;
        var imageRequestToken = 0;
        var lightbox = null;
        var lightboxImage = null;
        var lightboxCounter = null;
        var lightboxRequestToken = 0;

        if (!mainImage || !galleryMain || images.length === 0) {
            return;
        }
        var fallbackImage = mainImage.dataset.fallback || mainImage.src;

        mainImage.tabIndex = 0;
        mainImage.setAttribute("role", "button");

        function normalizeIndex(index) {
            return (index + images.length) % images.length;
        }

        function getDirection(nextIndex, preferredDirection) {
            if (preferredDirection) {
                return preferredDirection;
            }
            if (images.length < 2 || nextIndex === currentIndex) {
                return 1;
            }
            if (currentIndex === images.length - 1 && nextIndex === 0) {
                return 1;
            }
            if (currentIndex === 0 && nextIndex === images.length - 1) {
                return -1;
            }
            return nextIndex > currentIndex ? 1 : -1;
        }

        function updateGalleryControls() {
            thumbs.forEach(function (thumb, thumbIndex) {
                thumb.classList.toggle("active", thumbIndex === currentIndex);
                thumb.setAttribute("aria-current", thumbIndex === currentIndex ? "true" : "false");
            });

            dots.forEach(function (dot, dotIndex) {
                dot.classList.toggle("active", dotIndex === currentIndex);
                dot.setAttribute("aria-current", dotIndex === currentIndex ? "true" : "false");
            });
        }

        function removeTransitionImages() {
            galleryMain.querySelectorAll(".gallery-transition-image").forEach(function (image) {
                image.remove();
            });
        }

        function applyMainImage(src, direction, requestToken) {
            removeTransitionImages();

            var transitionImage = document.createElement("img");
            transitionImage.className = "gallery-transition-image";
            transitionImage.alt = mainImage.alt || "";
            transitionImage.src = src;
            transitionImage.style.setProperty("--gallery-slide-offset", direction < 0 ? "-22px" : "22px");
            galleryMain.appendChild(transitionImage);

            window.requestAnimationFrame(function () {
                transitionImage.classList.add("is-entering");
            });

            window.setTimeout(function () {
                if (requestToken !== imageRequestToken) {
                    transitionImage.remove();
                    return;
                }
                mainImage.src = src;
                galleryMain.classList.remove("is-transitioning");
                transitionImage.remove();
            }, 340);
        }

        function showImage(index, preferredDirection) {
            var nextIndex = normalizeIndex(index);
            var direction = getDirection(nextIndex, preferredDirection);

            if (nextIndex === currentIndex) {
                updateGalleryControls();
                return;
            }

            currentIndex = nextIndex;
            updateGalleryControls();

            var nextSrc = images[currentIndex] || fallbackImage;
            if (mainImage.src === nextSrc || mainImage.currentSrc === nextSrc) {
                galleryMain.classList.remove("is-transitioning");
                return;
            }

            var requestToken = ++imageRequestToken;
            var preload = new Image();
            galleryMain.classList.add("is-transitioning");

            preload.onload = function () {
                if (requestToken === imageRequestToken) {
                    applyMainImage(nextSrc, direction, requestToken);
                }
            };

            preload.onerror = function () {
                if (requestToken === imageRequestToken) {
                    applyMainImage(fallbackImage, direction, requestToken);
                }
            };

            preload.src = nextSrc;
        }

        function setLightboxImage(index, direction) {
            if (!lightboxImage || !lightboxCounter) {
                return;
            }

            var src = images[index] || fallbackImage;
            var requestToken = ++lightboxRequestToken;
            var preload = new Image();
            lightboxImage.classList.add("is-changing");
            lightboxImage.style.setProperty("--lightbox-slide-offset", direction < 0 ? "-18px" : "18px");

            function applyLightboxImage(nextSrc) {
                if (requestToken !== lightboxRequestToken) {
                    return;
                }
                lightboxImage.src = nextSrc;
                lightboxImage.alt = mainImage.alt || "";
                lightboxCounter.textContent = String(index + 1) + " / " + String(images.length);
                window.requestAnimationFrame(function () {
                    lightboxImage.classList.remove("is-changing");
                });
            }

            preload.onload = function () {
                applyLightboxImage(src);
            };
            preload.onerror = function () {
                applyLightboxImage(fallbackImage);
            };
            preload.src = src;
        }

        function closeImageLightbox() {
            if (!lightbox) {
                return;
            }
            lightbox.classList.remove("is-open");
            document.body.classList.remove("detail-modal-open");
            document.removeEventListener("keydown", handleLightboxKeydown);
        }

        function changeLightboxImage(delta) {
            if (images.length < 2) {
                return;
            }
            showImage(currentIndex + delta, delta);
            setLightboxImage(currentIndex, delta);
        }

        function handleLightboxKeydown(event) {
            if (!lightbox || !lightbox.classList.contains("is-open")) {
                return;
            }
            if (event.key === "Escape") {
                closeImageLightbox();
            }
            if (event.key === "ArrowLeft") {
                changeLightboxImage(-1);
            }
            if (event.key === "ArrowRight") {
                changeLightboxImage(1);
            }
        }

        function ensureImageLightbox() {
            if (lightbox) {
                return lightbox;
            }

            lightbox = document.createElement("div");
            lightbox.className = "gallery-lightbox";
            lightbox.setAttribute("role", "dialog");
            lightbox.setAttribute("aria-modal", "true");
            lightbox.setAttribute("aria-label", "Image preview");
            lightbox.innerHTML = [
                '<div class="gallery-lightbox-backdrop" data-lightbox-close></div>',
                '<div class="gallery-lightbox-dialog">',
                '<button class="gallery-lightbox-close" type="button" aria-label="Close image preview">&times;</button>',
                '<button class="gallery-lightbox-arrow gallery-lightbox-prev" type="button" aria-label="Previous image">&lsaquo;</button>',
                '<img class="gallery-lightbox-image" alt="">',
                '<button class="gallery-lightbox-arrow gallery-lightbox-next" type="button" aria-label="Next image">&rsaquo;</button>',
                '<div class="gallery-lightbox-counter"></div>',
                "</div>"
            ].join("");
            document.body.appendChild(lightbox);

            lightboxImage = lightbox.querySelector(".gallery-lightbox-image");
            lightboxCounter = lightbox.querySelector(".gallery-lightbox-counter");

            lightbox.querySelectorAll("[data-lightbox-close], .gallery-lightbox-close").forEach(function (closeTrigger) {
                closeTrigger.addEventListener("click", closeImageLightbox);
            });

            var lightboxPrev = lightbox.querySelector(".gallery-lightbox-prev");
            var lightboxNext = lightbox.querySelector(".gallery-lightbox-next");
            if (lightboxPrev) {
                lightboxPrev.addEventListener("click", function () {
                    changeLightboxImage(-1);
                });
            }
            if (lightboxNext) {
                lightboxNext.addEventListener("click", function () {
                    changeLightboxImage(1);
                });
            }

            return lightbox;
        }

        function openImageLightbox() {
            ensureImageLightbox();
            setLightboxImage(currentIndex, 1);
            lightbox.classList.add("is-open");
            document.body.classList.add("detail-modal-open");
            document.addEventListener("keydown", handleLightboxKeydown);
            var closeButton = lightbox.querySelector(".gallery-lightbox-close");
            if (closeButton) {
                closeButton.focus();
            }
        }

        thumbs.forEach(function (thumb) {
            thumb.addEventListener("click", function () {
                showImage(Number(thumb.dataset.index || 0));
            });
        });

        dots.forEach(function (dot) {
            dot.addEventListener("click", function () {
                showImage(Number(dot.dataset.index || 0));
            });
        });

        if (prev) {
            prev.addEventListener("click", function () {
                showImage(currentIndex - 1, -1);
            });
        }

        if (next) {
            next.addEventListener("click", function () {
                showImage(currentIndex + 1, 1);
            });
        }

        mainImage.addEventListener("click", openImageLightbox);
        mainImage.addEventListener("keydown", function (event) {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                openImageLightbox();
            }
        });

        if (photoButton) {
            photoButton.addEventListener("click", openImageLightbox);
        }

        updateGalleryControls();
    });

    var ratingLabels = ["请选择评分", "很差", "较差", "一般", "良好", "优秀"];

    document.querySelectorAll("[data-rating-widget]").forEach(function (widget) {
        var circles = Array.from(widget.querySelectorAll(".rating-circle"));
        var input = widget.querySelector('input[name="score"]');
        var text = widget.querySelector(".rating-text");
        var selected = Number(widget.dataset.selected || (input && input.value) || 0);

        function render(score, className) {
            var stateClass = className || "active";
            circles.forEach(function (circle) {
                var circleScore = Number(circle.dataset.score || 0);
                circle.classList.remove("active", "hover");
                circle.classList.toggle(stateClass, circleScore <= score);
            });
            if (text) {
                text.textContent = ratingLabels[score] || ratingLabels[0];
            }
        }

        render(selected);

        circles.forEach(function (circle) {
            circle.addEventListener("mouseenter", function () {
                render(Number(circle.dataset.score || 0), "hover");
            });

            circle.addEventListener("click", function () {
                selected = Number(circle.dataset.score || 0);
                if (input) {
                    input.value = String(selected);
                }
                render(selected);
            });
        });

        widget.addEventListener("mouseleave", function () {
            render(selected);
        });

        widget.addEventListener("submit", function (event) {
            if (!Number(input && input.value)) {
                event.preventDefault();
                if (text) {
                    text.textContent = "请先选择评分";
                }
            }
        });
    });

    document.querySelectorAll(".experience-rating.is-guest").forEach(function (widget) {
        widget.querySelectorAll(".rating-circle").forEach(function (circle) {
            circle.addEventListener("click", function () {
                window.location.href = widget.dataset.loginUrl || "/login";
            });
        });
    });

    document.querySelectorAll("[data-scroll-target], [data-login-url]").forEach(function (trigger) {
        trigger.addEventListener("click", function (event) {
            var loginUrl = trigger.dataset.loginUrl;
            var targetSelector = trigger.dataset.scrollTarget;
            if (loginUrl) {
                window.location.href = loginUrl;
                return;
            }
            if (targetSelector) {
                var target = document.querySelector(targetSelector);
                if (target) {
                    event.preventDefault();
                    target.scrollIntoView({ behavior: "smooth", block: "start" });
                    var textarea = target.querySelector("textarea");
                    if (textarea) {
                        setTimeout(function () {
                            textarea.focus();
                        }, 450);
                    }
                }
            }
        });
    });

    document.querySelectorAll(".favorite-float-form, .favorite-float-btn").forEach(function (element) {
        element.addEventListener("click", function (event) {
            event.stopPropagation();
        });
    });

    if (window.bootstrap) {
        document.querySelectorAll(".alert").forEach(function (alert) {
            setTimeout(function () {
                var instance = bootstrap.Alert.getOrCreateInstance(alert);
                instance.close();
            }, 4500);
        });
    }
});
