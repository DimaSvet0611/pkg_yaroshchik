const Tests = {
    assertEquals: function(expected, actual, name, epsilon = 1.0) {
        const diff = Math.abs(expected - actual);
        if (diff <= epsilon) {
            console.log(`Верно ${name}: ожидалось ~${expected}, получено ${actual}`);
        } else {
            console.error(`Ошибка ${name}: ожидалось ~${expected}, получено ${actual}`);
        }
    },

    run: function() {
        console.log("Запуск микро-тестов");
        
        const hls = Model.rgbToHls(255, 0, 0);
        this.assertEquals(0, hls.h, "RGB(255,0,0) -> HLS Hue", 0);
        this.assertEquals(50, hls.l, "RGB(255,0,0) -> HLS Lightness", 0);
        this.assertEquals(100, hls.s, "RGB(255,0,0) -> HLS Saturation", 0);

        const rgb = Model.hlsToRgb(0, 50, 100);
        this.assertEquals(255, rgb.r, "HLS(0,50,100) -> RGB Red", 0);
        this.assertEquals(0, rgb.g, "HLS(0,50,100) -> RGB Green", 0);
        this.assertEquals(0, rgb.b, "HLS(0,50,100) -> RGB Blue", 0);

        const xyz = Model.rgbToXyz(255, 0, 0, 'D65');
        this.assertEquals(41.24, xyz.x, "RGB(255,0,0) D65 -> XYZ X");
        this.assertEquals(21.26, xyz.y, "RGB(255,0,0) D65 -> XYZ Y");
        this.assertEquals(1.93, xyz.z, "RGB(255,0,0) D65 -> XYZ Z");

        const backToRgb = Model.xyzToRgb(41.24, 21.26, 1.93, 'D65', 'clipping');
        this.assertEquals(255, backToRgb.r, "XYZ -> RGB Red");
        this.assertEquals(0, backToRgb.g, "XYZ -> RGB Green");
        this.assertEquals(0, backToRgb.b, "XYZ -> RGB Blue");

        console.log("Тесты завершены");
    }
};

Tests.run();