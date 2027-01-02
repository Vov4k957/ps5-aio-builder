PS5 LM v70 United · макет для ручной упаковки

PPSA99575 содержит eboot.bin (LM), klein.bin (SD), общий libc.prx и пустые каталоги.
Веса в архив не входят. Не устанавливайте макет без окончательных манифестов.
Разместите проверенный комплект LM и Klein в models, графическую LoRA в loras/sd.
Оставьте исходные имена и права 0755 обоих SELF и libc.prx.
На ПК выполните stage.py --seal-manual из комплекта United v70 с отдельной описью.
Замените ps5lm-pack.id, klein.json и ps5sd-inventory.json вместе, добавьте ps5lm-modules.v1,
если он создан. Привязки клиента оставьте вне title. Упаковка PKG вручную.
