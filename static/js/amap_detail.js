(function () {
    function ready(callback) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", callback);
            return;
        }
        callback();
    }

    function escapeHtml(value) {
        return String(value || "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    function showEmpty(container, message) {
        container.classList.add("spot-map-empty");
        container.innerHTML = "<span>" + escapeHtml(message) + "</span>";
    }

    ready(function () {
        var container = document.getElementById("amapContainer");
        if (!container) {
            return;
        }

        var lng = Number.parseFloat(container.dataset.lng || "");
        var lat = Number.parseFloat(container.dataset.lat || "");
        var name = container.dataset.name || "当前景点";
        var address = container.dataset.address || "暂无地址信息";
        var position = [lng, lat];
        var modal = null;
        var modalMap = null;

        if (!Number.isFinite(lng) || !Number.isFinite(lat)) {
            showEmpty(container, "暂无精确定位信息，可根据地址查看");
            return;
        }

        if (!window.AMap || typeof window.AMap.Map !== "function") {
            showEmpty(container, "地图加载失败，请检查 Key 或网络");
            return;
        }

        function createSpotMap(target, zoom) {
            target.innerHTML = "";

            var map = new AMap.Map(target, {
                center: position,
                zoom: zoom,
                resizeEnable: true
            });

            var marker = new AMap.Marker({
                position: position,
                title: name,
                map: map
            });

            if (typeof AMap.ToolBar === "function") {
                map.addControl(new AMap.ToolBar());
            }
            if (typeof AMap.Scale === "function") {
                map.addControl(new AMap.Scale());
            }

            var infoWindow = new AMap.InfoWindow({
                content: '<div class="amap-info-window"><strong>' + escapeHtml(name) + '</strong><span>' + escapeHtml(address) + "</span></div>",
                offset: new AMap.Pixel(0, -32)
            });

            marker.on("click", function () {
                infoWindow.open(map, position);
            });
            infoWindow.open(map, position);

            return map;
        }

        function closeMapModal() {
            if (!modal) {
                return;
            }

            modal.classList.remove("is-open");
            document.body.classList.remove("detail-modal-open");
            document.removeEventListener("keydown", handleMapModalKeydown);

            var mapTarget = modal.querySelector(".spot-map-lightbox-map");
            if (modalMap && typeof modalMap.destroy === "function") {
                modalMap.destroy();
            }
            modalMap = null;
            if (mapTarget) {
                mapTarget.innerHTML = "";
            }
        }

        function handleMapModalKeydown(event) {
            if (event.key === "Escape") {
                closeMapModal();
            }
        }

        function ensureMapModal() {
            if (modal) {
                return modal;
            }

            modal = document.createElement("div");
            modal.className = "spot-map-lightbox";
            modal.setAttribute("role", "dialog");
            modal.setAttribute("aria-modal", "true");
            modal.setAttribute("aria-label", "Map preview");
            modal.innerHTML = [
                '<div class="spot-map-lightbox-backdrop" data-map-close></div>',
                '<div class="spot-map-lightbox-dialog">',
                '<button class="spot-map-lightbox-close" type="button" aria-label="Close map preview">&times;</button>',
                '<div class="spot-map-lightbox-map"></div>',
                "</div>"
            ].join("");
            document.body.appendChild(modal);

            modal.querySelectorAll("[data-map-close], .spot-map-lightbox-close").forEach(function (closeTrigger) {
                closeTrigger.addEventListener("click", closeMapModal);
            });

            return modal;
        }

        function openMapModal() {
            ensureMapModal();
            modal.classList.add("is-open");
            document.body.classList.add("detail-modal-open");
            document.addEventListener("keydown", handleMapModalKeydown);

            window.setTimeout(function () {
                var mapTarget = modal.querySelector(".spot-map-lightbox-map");
                if (!mapTarget) {
                    return;
                }
                if (modalMap) {
                    modalMap.setCenter(position);
                    modalMap.setZoom(16);
                    modalMap.resize();
                    return;
                }
                modalMap = createSpotMap(mapTarget, 16);
                var closeButton = modal.querySelector(".spot-map-lightbox-close");
                if (closeButton) {
                    closeButton.focus();
                }
            }, 0);
        }

        try {
            container.classList.remove("spot-map-empty");
            var inlineMap = createSpotMap(container, 15);
            container.classList.add("is-map-ready");

            var expandButton = document.createElement("button");
            expandButton.className = "spot-map-expand-btn";
            expandButton.type = "button";
            expandButton.setAttribute("aria-label", "放大地图");
            expandButton.textContent = "⛶";
            expandButton.addEventListener("click", function (event) {
                event.stopPropagation();
                openMapModal();
            });
            container.appendChild(expandButton);

            inlineMap.on("click", openMapModal);
        } catch (error) {
            showEmpty(container, "地图加载失败，请检查 Key 或网络");
        }
    });
})();
