// SPDX-License-Identifier: GPL-3.0-or-later
// The persisted profile is never sorted. Rows refer to keys, not display positions.
constexpr int key2(const char *key) {
    for(int i=0;i<profile11::count;++i){
        const char *a=key,*b=profile11::entries[i].key;
        while(*a && *a==*b){++a;++b;}
        if(*a==*b)return i;
    }
    return -1;
}
constexpr SettingRow option2(int group,const char *key,const char *help) {
    const int i=key2(key); // unknown keys fail constant evaluation
    return {Setting(int(Setting::config11)+i),profile11::entries[i].label,help,group,false};
}
constexpr SettingRow modelRows2[]={
    {Setting::auto_load,"Запуск и интерфейс","Экран, проверка файлов и загрузка модели",0,true},
    option2(0,"PS5LM_HEADLESS","Оставляет сервер активным без графики. Удерживайте X 5 с для входа."),
    option2(0,"PS5LM_FILE_CHECK","Быстрый режим использует проверенные хеши. Полный читает все файлы."),
    {Setting::sounds,"Звуки","Звуки навигации и подтверждений на телевизоре.",0,false},
    option2(0,"--mmproj","Подключать модуль изображений, если он есть в пакете."),
    option2(0,"-fit","Автоподбор загрузки под доступную память."),
    option2(0,"-lm","Способ размещения и чтения весов модели."),
    option2(0,"-lzm","Загружать данные по мере обращения."),
    {Setting::auto_load,"Генерация и DFlash2","Параметры ответа и черновой модели",1,true},
    option2(1,"PS5LM_MINP","Порог вероятности относительно лучшего токена. Ноль отключает фильтр."),
    option2(1,"PS5LM_SEED","Начальное значение генератора случайных чисел."),
    option2(1,"PS5LM_BUDGET","Политика ограничения рассуждений при повторах."),
    option2(1,"--spec-type","Использовать черновую модель для предложения токенов."),
    option2(1,"--spec-draft-n-max","Максимум токенов за окно при включённом DFlash2."),
    option2(1,"LLAMA_REPLY_AS_GENERATED","Режим передачи сгенерированных токенов ответа."),
    {Setting::auto_load,"Контекст и KV","Размер окна и точность хранения",2,true},
    option2(2,"-c","Общее окно для истории, инструментов и ответа."),
    option2(2,"-ctk","Точность хранения ключей внимания."),
    option2(2,"-ctv","Точность хранения значений внимания."),
    option2(2,"-fa","Оптимизированное вычисление внимания."),
    option2(2,"PS5LM_KPOOL","Повторное использование позиций KPool в пакетах."),
    {Setting::auto_load,"Кэш и контрольные точки","Восстановление диалога из памяти и с SSD",3,true},
    option2(3,"--cache-disk","Каталог сохранённых состояний на SSD."),
    option2(3,"--cache-disk-mib","Ограничение размера кэша состояний."),
    option2(3,"--cache-idle-slots","Сохранять состояние свободного слота."),
    option2(3,"--cache-ram","Резерв под повторные запросы в оперативной памяти."),
    option2(3,"--checkpoint-min-step","Минимальное расстояние между точками, токенов."),
    option2(3,"--ctx-checkpoints","Число точек восстановления контекста."),
    option2(3,"--slot-save-path","Каталог для ручного сохранения состояния."),
    option2(3,"--sys-cache-dir","Каталог для повторного использования системного префикса."),
    option2(3,"--sys-cache-mib","Ограничение объёма системных префиксов."),
    {Setting::auto_load,"MoE и APR","Эксперты, маршрутизатор и чтение весов",4,true},
    option2(4,"--moe-cache-mib","Память под загруженные веса экспертов."),
    option2(4,"--moe-stream","Читать недостающих экспертов с SSD."),
    option2(4,"LLAMA_GATE_INP_QUANT","Точность выбора экспертов."),
    option2(4,"LLAMA_STREAM_ROWS","Подгружать необходимые строки весов."),
    option2(4,"LLAMA_STREAM_TOK_EMBD","Подгружать векторы входных токенов."),
    option2(4,"PS5LM_APR236","Порядок чтения экспертов из банка APR."),
    option2(4,"PS5LM_COPY236","Размер порций и организация копирования."),
    option2(4,"PS5LM_ROWS236","Как обрабатывать повторяющиеся строки входа."),
    option2(4,"PS5LM_HINTS","Подсказки чтения при проверке черновика."),
    {Setting::auto_load,"Vulkan и пакеты","Вычисления GPU и обработка ввода",5,true},
    option2(5,"-ngl","Количество слоёв, передаваемых на GPU."),
    option2(5,"-b","Верхняя граница размера входного пакета."),
    option2(5,"-ub","Количество токенов в одном вычислительном микропакете."),
    option2(5,"GGML_VK_PRERECORD","Заранее записывать команды GPU."),
    {Setting::auto_load,"Сервер и инструменты","Сеть, слоты и файловые операции",6,true},
    option2(6,"--host","Сетевые интерфейсы, принимающие подключения."),
    option2(6,"--port","Порт локального API."),
    option2(6,"-np","Количество параллельных диалогов."),
    {Setting::tools,"Файловые инструменты","Файловые операции веб-чата в рабочей папке PS5LM.",6,false},
    {Setting::scratch_limit,"Порог предупреждения, ГиБ","Предупреждение при превышении объёма рабочей папки.",6,false},
    {Setting::auto_load,"Диагностика","Сбор статистики и технические отчёты",7,true},
    {Setting::introspect,"Диагностика через API","Доступ к численным данным модели через API. Требуется перезапуск.",7,false},
    {Setting::report_kernel_log,"Журнал ядра в отчёте","Добавлять системные записи к отчёту об ошибке.",7,false},
    option2(7,"PS5LM_QUANT","Собирать показатели по точности и загрузке весов."),
    option2(7,"PS5LM_TRACE236","Собирать выборку обращений к экспертам."),
    option2(7,"PS5LM_DETAIL2","Детализация счётчиков по слоям."),
    option2(7,"PS5LM_MEASURE_FINAL","Уровень измерений. Синхронные пробы влияют на скорость."),
    {Setting::auto_load,"Эксперименты","Отдельные режимы для сравнения на PS5",8,true},

    {Setting::auto_load,"Эксперты и SSD","Память и ожидание чтения",9,true},
    option2(9,"PS5LM_CACHE236","Выбор кандидата на вытеснение."),
    option2(9,"PS5LM_FFN236","Разбивка расчёта и совмещение с чтением."),
    option2(9,"PS5LM_IQ236","Распределение памяти между форматами весов."),
    option2(9,"PS5LM_PAIR_FINAL","Оценка стоимости удаления пары контрольных точек."),
    option2(9,"PS5LM_PREFETCH_FINAL","Ограничение необязательных чтений по задержке."),
    option2(9,"PS5LM_ROUTER2","Раздельный или объединённый выбор экспертов."),
    option2(9,"PS5LM_SHADOW","Проверка прогноза маршрутизатора."),
    {Setting::auto_load,"Внимание и Vulkan","Вычисления и рабочие буферы",10,true},
    option2(10,"PS5LM_INDEX2","Группировка позиций перед выбором лучших."),
    option2(10,"PS5LM_PACK2","Объединение совместимых входных проекций."),
    option2(10,"PS5LM_PREFILL2","Группировка длинного ввода."),
    option2(10,"PS5LM_QSA2","Порог перехода к разреженному вниманию."),
    option2(10,"PS5LM_RECORD2","Исключение известных отказов при предзаписи."),
    option2(10,"PS5LM_ROWS_FINAL","Контроль упаковки строк одного эксперта."),
    option2(10,"PS5LM_STATE2","Фиксация и откат рекуррентного состояния."),
    {Setting::auto_load,"Генерация","Черновик и выбор токенов",11,true},
    option2(11,"PS5LM_HEAD2","Уменьшение числа выходных строк черновика."),
    option2(11,"PS5LM_REPEAT2","Поиск совпадений в уже сгенерированном коде."),
    option2(11,"PS5LM_SAMPLE2","Варианты выборки без спекулятивного декодирования."),
    option2(11,"PS5LM_WINDOW236","Размер вычислительного окна без черновика."),
};
constexpr int nGroups2=12, nRoot2=9, experiments2=8;
constexpr int nCatalog2=sizeof(modelRows2)/sizeof(*modelRows2);
static_assert(nCatalog2==profile11::count+5+nGroups2);
constexpr bool verify2(){
    for(int i=0;i<nCatalog2;++i)for(int j=0;j<i;++j){
        const auto &a=modelRows2[i],&b=modelRows2[j];
        if(!a.header && !b.header && a.id==b.id)return false;
    }
    return true;
}
static_assert(verify2());
constexpr int kCategoryCount=3,kDiagnostics=2,page11=7;
constexpr SettingCategory kCategories[]={
    {"Параметры",{},0},
    {"Обслуживание",{
        {Setting::storage,"Хранилище PS5LM","Расположение данных приложения"},
        {Setting::debug_report,"Создать отчёт","Техническая диагностика приложения"},
        {Setting::clear_scratch,"Очистить рабочую папку","Удаляет файлы, созданные инструментами веб-чата"}
    },3},
    {"Журнал",{},0}
};
inline bool expanded2(unsigned mask,int group){return (mask & (1u<<group))!=0;}
inline SettingCategory view2(int cat,unsigned mask){
    auto c=kCategories[cat];
    if(cat==0)for(auto &r:modelRows2){
        if(r.group>=nRoot2 && !expanded2(mask,experiments2))continue;
        if(r.header || expanded2(mask,r.group))c.rows[c.count++]=r;
    }
    return c;
}
inline int first11(int category,int row,unsigned mask){
    return std::clamp(row-3,0,std::max(0,view2(category,mask).count-page11));
}
inline bool up2(const SettingCategory &c,int &row,unsigned &mask){
    auto r=c.rows[row];
    if(r.header && expanded2(mask,r.group)){mask&=~(1u<<r.group);return true;}
    if(r.header && r.group<nRoot2)return false;
    int parent=r.header?experiments2:r.group;
    while(row>0 && !(c.rows[row].header && c.rows[row].group==parent))--row;
    return true;
}
