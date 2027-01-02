// Generado por build.py: no editar.
import Toybox.Lang;

class Arte {
    const MATES = ["snail", "gull", "sloth", "capy", "hedgehog", "duck", "lizard", "raccoon", "crab", "beetle", "octopus", "goat", "frog", "ostrich", "mushroom", "otter", "armadillo", "cat", "bear", "bat", "owl", "fox", "penguin", "turtle", "rabbit", "seal", "squirrel", "heron", "dog", "gorilla", "mole", "kangaroo", "flamingo", "walrus", "gecko", "dormouse", "koala", "shrimp", "iguana", "pelican", "possum", "gator", "turkey", "bull", "lobster", "cricket", "emu", "starfish", "badger", "manatee", "pug"];
    const BOSSES = ["boss_threshold", "boss_threshold2", "boss_threshold3", "boss_vo2", "boss_vo22", "boss_vo23", "boss_test", "boss_test2", "boss_test3", "boss_long", "boss_long2", "boss_long3", "boss_threshold4", "boss_threshold5", "boss_vo24", "boss_vo25", "boss_test4", "boss_test5", "boss_long4", "boss_long5", "boss_threshold6", "boss_threshold7", "boss_vo26", "boss_vo27", "boss_test6", "boss_test7", "boss_long6", "boss_long7", "boss_threshold8", "boss_threshold9", "boss_vo28", "boss_vo29", "boss_test8", "boss_test9", "boss_long8", "boss_long9"];

    function initialize() {
    }

    // Dibujo que el reloj lleva dentro, o null si no lo conoce
    function find(n as String) as ResourceId? {
        switch (n) {
            case "s_snail": return Rez.Drawables.s_snail;
            case "s_gull": return Rez.Drawables.s_gull;
            case "s_sloth": return Rez.Drawables.s_sloth;
            case "s_capy": return Rez.Drawables.s_capy;
            case "s_hedgehog": return Rez.Drawables.s_hedgehog;
            case "s_duck": return Rez.Drawables.s_duck;
            case "s_lizard": return Rez.Drawables.s_lizard;
            case "s_raccoon": return Rez.Drawables.s_raccoon;
            case "s_crab": return Rez.Drawables.s_crab;
            case "s_beetle": return Rez.Drawables.s_beetle;
            case "s_octopus": return Rez.Drawables.s_octopus;
            case "s_goat": return Rez.Drawables.s_goat;
            case "s_frog": return Rez.Drawables.s_frog;
            case "s_ostrich": return Rez.Drawables.s_ostrich;
            case "s_mushroom": return Rez.Drawables.s_mushroom;
            case "s_otter": return Rez.Drawables.s_otter;
            case "s_armadillo": return Rez.Drawables.s_armadillo;
            case "s_cat": return Rez.Drawables.s_cat;
            case "s_bear": return Rez.Drawables.s_bear;
            case "s_bat": return Rez.Drawables.s_bat;
            case "s_owl": return Rez.Drawables.s_owl;
            case "s_fox": return Rez.Drawables.s_fox;
            case "s_penguin": return Rez.Drawables.s_penguin;
            case "s_turtle": return Rez.Drawables.s_turtle;
            case "s_rabbit": return Rez.Drawables.s_rabbit;
            case "s_seal": return Rez.Drawables.s_seal;
            case "s_squirrel": return Rez.Drawables.s_squirrel;
            case "s_heron": return Rez.Drawables.s_heron;
            case "s_dog": return Rez.Drawables.s_dog;
            case "s_gorilla": return Rez.Drawables.s_gorilla;
            case "s_mole": return Rez.Drawables.s_mole;
            case "s_kangaroo": return Rez.Drawables.s_kangaroo;
            case "s_flamingo": return Rez.Drawables.s_flamingo;
            case "s_walrus": return Rez.Drawables.s_walrus;
            case "s_gecko": return Rez.Drawables.s_gecko;
            case "s_dormouse": return Rez.Drawables.s_dormouse;
            case "s_koala": return Rez.Drawables.s_koala;
            case "s_shrimp": return Rez.Drawables.s_shrimp;
            case "s_iguana": return Rez.Drawables.s_iguana;
            case "s_pelican": return Rez.Drawables.s_pelican;
            case "s_possum": return Rez.Drawables.s_possum;
            case "s_gator": return Rez.Drawables.s_gator;
            case "s_turkey": return Rez.Drawables.s_turkey;
            case "s_bull": return Rez.Drawables.s_bull;
            case "s_lobster": return Rez.Drawables.s_lobster;
            case "s_cricket": return Rez.Drawables.s_cricket;
            case "s_emu": return Rez.Drawables.s_emu;
            case "s_starfish": return Rez.Drawables.s_starfish;
            case "s_badger": return Rez.Drawables.s_badger;
            case "s_manatee": return Rez.Drawables.s_manatee;
            case "s_pug": return Rez.Drawables.s_pug;
            case "s_boss_threshold": return Rez.Drawables.s_boss_threshold;
            case "s_boss_threshold_ko": return Rez.Drawables.s_boss_threshold_ko;
            case "s_boss_threshold2": return Rez.Drawables.s_boss_threshold2;
            case "s_boss_threshold2_ko": return Rez.Drawables.s_boss_threshold2_ko;
            case "s_boss_threshold3": return Rez.Drawables.s_boss_threshold3;
            case "s_boss_threshold3_ko": return Rez.Drawables.s_boss_threshold3_ko;
            case "s_boss_vo2": return Rez.Drawables.s_boss_vo2;
            case "s_boss_vo2_ko": return Rez.Drawables.s_boss_vo2_ko;
            case "s_boss_vo22": return Rez.Drawables.s_boss_vo22;
            case "s_boss_vo22_ko": return Rez.Drawables.s_boss_vo22_ko;
            case "s_boss_vo23": return Rez.Drawables.s_boss_vo23;
            case "s_boss_vo23_ko": return Rez.Drawables.s_boss_vo23_ko;
            case "s_boss_test": return Rez.Drawables.s_boss_test;
            case "s_boss_test_ko": return Rez.Drawables.s_boss_test_ko;
            case "s_boss_test2": return Rez.Drawables.s_boss_test2;
            case "s_boss_test2_ko": return Rez.Drawables.s_boss_test2_ko;
            case "s_boss_test3": return Rez.Drawables.s_boss_test3;
            case "s_boss_test3_ko": return Rez.Drawables.s_boss_test3_ko;
            case "s_boss_long": return Rez.Drawables.s_boss_long;
            case "s_boss_long_ko": return Rez.Drawables.s_boss_long_ko;
            case "s_boss_long2": return Rez.Drawables.s_boss_long2;
            case "s_boss_long2_ko": return Rez.Drawables.s_boss_long2_ko;
            case "s_boss_long3": return Rez.Drawables.s_boss_long3;
            case "s_boss_long3_ko": return Rez.Drawables.s_boss_long3_ko;
            case "s_boss_threshold4": return Rez.Drawables.s_boss_threshold4;
            case "s_boss_threshold4_ko": return Rez.Drawables.s_boss_threshold4_ko;
            case "s_boss_threshold5": return Rez.Drawables.s_boss_threshold5;
            case "s_boss_threshold5_ko": return Rez.Drawables.s_boss_threshold5_ko;
            case "s_boss_vo24": return Rez.Drawables.s_boss_vo24;
            case "s_boss_vo24_ko": return Rez.Drawables.s_boss_vo24_ko;
            case "s_boss_vo25": return Rez.Drawables.s_boss_vo25;
            case "s_boss_vo25_ko": return Rez.Drawables.s_boss_vo25_ko;
            case "s_boss_test4": return Rez.Drawables.s_boss_test4;
            case "s_boss_test4_ko": return Rez.Drawables.s_boss_test4_ko;
            case "s_boss_test5": return Rez.Drawables.s_boss_test5;
            case "s_boss_test5_ko": return Rez.Drawables.s_boss_test5_ko;
            case "s_boss_long4": return Rez.Drawables.s_boss_long4;
            case "s_boss_long4_ko": return Rez.Drawables.s_boss_long4_ko;
            case "s_boss_long5": return Rez.Drawables.s_boss_long5;
            case "s_boss_long5_ko": return Rez.Drawables.s_boss_long5_ko;
            case "s_boss_threshold6": return Rez.Drawables.s_boss_threshold6;
            case "s_boss_threshold6_ko": return Rez.Drawables.s_boss_threshold6_ko;
            case "s_boss_threshold7": return Rez.Drawables.s_boss_threshold7;
            case "s_boss_threshold7_ko": return Rez.Drawables.s_boss_threshold7_ko;
            case "s_boss_vo26": return Rez.Drawables.s_boss_vo26;
            case "s_boss_vo26_ko": return Rez.Drawables.s_boss_vo26_ko;
            case "s_boss_vo27": return Rez.Drawables.s_boss_vo27;
            case "s_boss_vo27_ko": return Rez.Drawables.s_boss_vo27_ko;
            case "s_boss_test6": return Rez.Drawables.s_boss_test6;
            case "s_boss_test6_ko": return Rez.Drawables.s_boss_test6_ko;
            case "s_boss_test7": return Rez.Drawables.s_boss_test7;
            case "s_boss_test7_ko": return Rez.Drawables.s_boss_test7_ko;
            case "s_boss_long6": return Rez.Drawables.s_boss_long6;
            case "s_boss_long6_ko": return Rez.Drawables.s_boss_long6_ko;
            case "s_boss_long7": return Rez.Drawables.s_boss_long7;
            case "s_boss_long7_ko": return Rez.Drawables.s_boss_long7_ko;
            case "s_boss_threshold8": return Rez.Drawables.s_boss_threshold8;
            case "s_boss_threshold8_ko": return Rez.Drawables.s_boss_threshold8_ko;
            case "s_boss_threshold9": return Rez.Drawables.s_boss_threshold9;
            case "s_boss_threshold9_ko": return Rez.Drawables.s_boss_threshold9_ko;
            case "s_boss_vo28": return Rez.Drawables.s_boss_vo28;
            case "s_boss_vo28_ko": return Rez.Drawables.s_boss_vo28_ko;
            case "s_boss_vo29": return Rez.Drawables.s_boss_vo29;
            case "s_boss_vo29_ko": return Rez.Drawables.s_boss_vo29_ko;
            case "s_boss_test8": return Rez.Drawables.s_boss_test8;
            case "s_boss_test8_ko": return Rez.Drawables.s_boss_test8_ko;
            case "s_boss_test9": return Rez.Drawables.s_boss_test9;
            case "s_boss_test9_ko": return Rez.Drawables.s_boss_test9_ko;
            case "s_boss_long8": return Rez.Drawables.s_boss_long8;
            case "s_boss_long8_ko": return Rez.Drawables.s_boss_long8_ko;
            case "s_boss_long9": return Rez.Drawables.s_boss_long9;
            case "s_boss_long9_ko": return Rez.Drawables.s_boss_long9_ko;
            case "b_aeropuerto": return Rez.Drawables.b_aeropuerto;
            case "b_arena_clock": return Rez.Drawables.b_arena_clock;
            case "b_arena_forge": return Rez.Drawables.b_arena_forge;
            case "b_arena_ice": return Rez.Drawables.b_arena_ice;
            case "b_arena_reef": return Rez.Drawables.b_arena_reef;
            case "b_boss_arena": return Rez.Drawables.b_boss_arena;
            case "b_camino_ciudad": return Rez.Drawables.b_camino_ciudad;
            case "b_camino_mar": return Rez.Drawables.b_camino_mar;
            case "b_cuarto_sol": return Rez.Drawables.b_cuarto_sol;
            case "b_gimnasio": return Rez.Drawables.b_gimnasio;
            case "b_nieve": return Rez.Drawables.b_nieve;
            case "b_pista": return Rez.Drawables.b_pista;
            case "b_salida": return Rez.Drawables.b_salida;
            case "b_sofa": return Rez.Drawables.b_sofa;
        }
        return null;
    }

    function frases(k as String) as Array<String> {
        switch (k) {
            case "rapido": return ["¡QUÉ HACES, MANÍN!", "¡ILLO, QUE VUELAS!", "¿SUAVE, DICES?", "¡FRENA, CHACHO!", "¿TE PERSIGUEN?", "¡QUE NO HAY BUS!"];
            case "rapido_otra_vez": return ["¡OTRA VEZ, MANÍN!", "¿HABLO SOLO O QUÉ?", "ME VOY A MI NIDO", "¡QUÉ PARRAQUE!"];
            case "lento": return ["¡TE PESA EL CULO!", "¡DAAALE, MANÍN!", "¿VAS DE PASEO?", "¡VENGA, ESE GARBO!", "¡QUE ME DUERMO!"];
            case "clavada": return ["¡OLE TÚ!", "¡QUÉ ARTE, ILLO!", "¡ESO LO ENMARCO!", "¡TOMA CASTAÑA!"];
            case "obedece": return ["ASÍ ME GUSTA", "¡ME HA HECHO CASO!", "¡ME EMOCIONO, EH!"];
            case "ultima": return ["¡LA ÚLTIMA, ILLO!", "¡VACÍA EL SACO!"];
            case "ganado": return ["¡K.O., MANÍN!", "¡LLORO, EH, LLORO!", "¡ESE ES MI NIÑO!"];
        }
        return ["¡VENGA!"];
    }
}
