# Test set results: hy-mt2-1.8b (mt)

## A1 (level A)

> This web service publishes a map of the municipal boundaries of the region.

Context: service: National mapping portal; group: Administrative boundaries

| | translation |
|---|---|
| fr | FAILED: HTTP Error 500: Internal Server Error |
| it | Questo servizio web pubblica una mappa dei confini municipali della regione. |
| de | Dieser Webdienst veröffentlicht eine Karte der kommunalen Grenzen der Region. |
| es | Este servicio web publica un mapa de los límites administrativos de la región. |

## A2 (level A)

> The data are updated every year and can be downloaded free of charge.

Context: service: Open data portal; group: Downloads

| | translation |
|---|---|
| fr | Les données sont mises à jour chaque année et peuvent être téléchargées gratuitement. |
| it | I dati vengono aggiornati ogni anno e possono essere scaricati gratuitamente. |
| de | Die Daten werden jedes Jahr aktualisiert und können kostenlos heruntergeladen werden. |
| es | Los datos se actualizan cada año y pueden descargarse de forma gratuita. |

## A3 (level A)

> The layer shows the main roads and railways of the country.

Context: service: National mapping portal; group: Transport

| | translation |
|---|---|
| fr | La couche de données montre les routes principales et les voies ferrées du pays. |
| it | Il layer mostra le strade principali e i ferrovie del paese. |
| de | Die Layer zeigt die wichtigsten Straßen und Eisenbahnen des Landes an. |
| es | La capa muestra las carreteras y vías férreas principales del país. |

## A4 (level A)

> Click on the map to display the information about the selected object.

Context: service: Regional web map; group: Help

| | translation |
|---|---|
| fr | Cliquez sur la carte pour afficher les informations concernant l'objet sélectionné. |
| it | Clicca sul mappe per visualizzare le informazioni sull'oggetto selezionato. |
| de | Klicken Sie auf die Karte, um die Informationen über das ausgewählte Objekt anzuzeigen. |
| es | Haga clic en el mapa para mostrar la información sobre el objeto seleccionado. |

## A5 (level A)

> The service is provided by the national mapping agency.

Context: service: Geodata catalogue; group: About

| | translation |
|---|---|
| fr | Le service est fourni par l’agence de cartographie nationale. |
| it | Il servizio è fornito dall’agenzia cartografica nazionale. |
| de | Der Dienst wird von der nationalen Kartierbehörde bereitgestellt. |
| es | El servicio es proporcionado por la agencia de mapeo nacional. |

## B1 (level B)

> The relief layer is derived from a 5 m digital elevation model.

Context: service: Elevation WMS; group: Terrain; keywords: DEM; hillshade

Senses to respect:
- **relief**: terrain form shown on the map, not a sculpture or an emotion
- **layer**: map layer of a service, not a geological or physical layer
- **digital elevation model**: established term (DEM)

| | translation |
|---|---|
| fr | La couche de relief est basée sur un modèle numérique de niveau de 5 m. |
| it | Il livello di rilievo è derivato da un modello digitale di elevazione di 5 metri. |
| de | Die Reliefkartenlayer basiert auf einem 5-m-Digitalspiegelmodell. |
| es | La capa de relieve está basada en un modelo numérico de elevación de 5 metros. |

## B2 (level B)

> Each sheet of the series covers an area of 10 by 10 km.

Context: service: Topographic map WMTS; group: Map series; keywords: 1:25 000; map series

Senses to respect:
- **sheet**: map sheet of a series (feuille / foglio / Kartenblatt / hoja), not a sheet of paper or a spreadsheet
- **series**: map series

| | translation |
|---|---|
| fr | Chaque feuille de la série couvre une zone de 10 par 10 km. |
| it | Ogni foglio della serie copre un'area di 10 by 10 km. |
| de | Jede Seite der Serie umfasst ein Gebiet von 10 × 10 km. |
| es | Cada hoja de la serie abarca un área de 10 por 10 km. |

## B3 (level B)

> The feature class contains the polygons of the protected areas.

Context: service: Environment WFS; group: Protected areas; keywords: INSPIRE; polygons

Senses to respect:
- **feature class**: GIS term: a set of geographic objects of one type, not a film feature or a characteristic
- **polygons**: geometry type

| | translation |
|---|---|
| fr | Le classement de données contient les polygones des zones protégées. |
| it | La classe di dati contiene i poligoni delle aree protette. |
| de | Die Feature-Klasse enthält die Polygonen der Schutzgebiete. |
| es | La clase de datos contiene los polígonos de las áreas protegidas. |

## B4 (level B)

> Tiles are cached at each zoom level to speed up the display.

Context: service: Basemap WMTS; group: Technical notes; keywords: cache; zoom

Senses to respect:
- **tiles**: map tiles of a cached pyramid, not floor or roof tiles
- **cached**: stored in advance by the server
- **zoom level**: level of the tile pyramid

| | translation |
|---|---|
| fr | Les tiles sont chargés à chaque niveau de zoom pour accélérer la visualisation. |
| it | Le tessere vengono salvate in cache a ogni livello di zoom per accelerare la visualizzazione. |
| de | Die Tiles werden auf jedem Zoom-Level gespeichert, um die Anzeige zu beschleunigen. |
| es | Las tarjas se almacenan en caché a cada nivel de zoom para acelerar la visualización. |

## B5 (level B)

> The raster is projected in Lambert-93 and resampled with the nearest neighbour method.

Context: service: Orthophoto WMS; group: Processing; keywords: raster; Lambert-93

Senses to respect:
- **raster**: grid-of-cells image data, not a printing or typographic term
- **projected**: cartographic projection, not shown on a screen
- **resampled**: raster resampling
- **nearest neighbour**: resampling method (plus proche voisin / nächster Nachbar ...), not a neighbour in the street

| | translation |
|---|---|
| fr | Le raster est projeté selon le Lambert-93 et redimensionné par la méthode du voisinage le plus proche. |
| it | Il raster è proiettato in formato Lambert-93 e ricamificato con il metodo del vicino più vicino. |
| de | Das Raster ist in Lambert-93 projiziert und mit der nahesten Nachbarmethode erweitert. |
| es | El raster está proyectado en Lambert-93 y reproducido con el método del vecino más cercano. |

## C1 (level C)

> Slope and aspect are computed from the DEM, then reclassified into avalanche-prone classes, with the 30° threshold masking the starting zones.

Context: service: Avalanche hazard WMS; group: Terrain analysis; keywords: DEM; slope; avalanche

Senses to respect:
- **aspect**: compass direction a slope faces (exposition / esposizione / Exposition / orientación), not an appearance
- **slope**: terrain gradient in degrees
- **reclassified**: raster reclassification
- **masking**: excluding cells from a raster, not hiding a face
- **starting zones**: avalanche release areas (zones de départ), not the start of a race

| | translation |
|---|---|
| fr | La pente et l’aspect sont calculés à partir du DEM, puis réclassés dans des catégories à risque d’avalanche, avec le seuil de 30° qui masque les zones de départ. |
| it | La pendenza e l'aspetto sono calcolati dal DEM, per poi essere reclasificati in classi ad alta rischio di avalanchi, con il limite di 30° che maschera le zone di partenza. |
| de | Die Hangneigung und -Ausrichtung werden aus dem DEM berechnet und anschließend in Klassen für Lawinengefahr umgeordnet, wobei der Schwellwert von 30° die Ausgangszonen verdeckt. |
| es | La pendiente y el aspecto se calculan a partir del DEM, luego se clasifican en categorías de riesgo de avalanches, donde el umbral de 30° oculta las zonas iniciales. |

## C2 (level C)

> The shaded relief is draped over the contour lines and the hypsometric tints, which are generalized at small scales.

Context: service: Topographic map WMS; group: Cartographic design; keywords: hillshade; contour lines; generalisation

Senses to respect:
- **shaded relief**: hillshade rendering of terrain (estompage / rilievo ombreggiato / Schummerung / relieve sombreado)
- **draped**: overlaid on another surface layer
- **hypsometric tints**: elevation colour bands
- **generalized**: cartographic generalisation (simplification for scale), not 'made general'
- **small scales**: small scale = large area, little detail (e.g. 1:1,000,000), not a small size

| | translation |
|---|---|
| fr | Le relief sombre est décoré sur les lignes de contour et les nuances hypométriques, qui sont généralisées à petite échelle. |
| it | Il rilievo ombreggiato è posizionato sopra le linee di contorno e i toni ipometrici, che sono generalizzati su piccole scale. |
| de | Der verhüllte Relief liegt auf den Kontourlinien und den hüpsometrischen Farbtönen, die in kleinen Maßstäben generalisiert sind. |
| es | El relevo sombreado se extiende sobre las líneas de contorno y los tonos hipométricos, que están generalizados a pequeñas escalas. |

## C3 (level C)

> The layer is queryable, but only the features within the current extent are returned, and attributes flagged as restricted are not exposed.

Context: service: Cadastre WFS; group: Data model; keywords: queryable; attributes; extent

Senses to respect:
- **queryable**: supports feature-info requests
- **features**: geographic objects returned by the service
- **extent**: bounding rectangle of the current map view (emprise / estensione / Ausdehnung / extensión)
- **attributes**: data fields of the objects, not qualities
- **exposed**: published by the service, not displayed to the eye

| | translation |
|---|---|
| fr | Le couche est consultable, mais seuls les éléments situés dans l’étendue actuelle sont affichés, et les attributs marqués comme restreints ne sont pas exposés. |
| it | Il livello è consultabile, ma vengono restituiti solo i dati presenti nell'ambito attuale, e gli attributi segnalati come restrittiti non sono esposti. |
| de | Die Layer ist abrufbar, aber nur die Elemente innerhalb des aktuellen Bereichs werden geliefert, und Attribute, die als eingeschränkt markiert sind, werden nicht angezeigt. |
| es | El layer es consultable, pero solo se devuelven las características dentro del alcance actual, y los atributos marcados como restringidos no se exponen. |

## C4 (level C)

> Where the footprint of a building straddles two parcels, the building is assigned to the parcel containing its centroid.

Context: service: Cadastre WMS; group: Buildings and parcels; keywords: building footprint; parcel; centroid

Senses to respect:
- **footprint**: ground outline of a building (emprise au sol / impronta / Grundriss / huella), not a footprint on the ground
- **parcels**: cadastral land parcels, not postal parcels
- **centroid**: geometric centre of a polygon
- **straddles**: lies across the boundary of two parcels

| | translation |
|---|---|
| fr | Lorsque le périmètre d’un bâtiment coupe deux parcelles, le bâtiment est attribué à la parcelle qui contient son centre de gravité. |
| it | Quando il perimetro di un edificio si estende su due parchi, l’edificio viene assegnato al parco che contiene il suo centroide. |
| de | Wenn das Grundstück eines Gebäudes zwei Parzellen berührt, wird das Gebäude dem Parzellengebiet zugeordnet, in dem sich sein Centroid befindet. |
| es | Cuando el terreno de un edificio se extiende sobre dos parcelas, el edificio se asigna a la parcela que contiene su centroide. |

## C5 (level C)

> Snow depth is interpolated between stations by kriging, with the elevation as external drift, and displayed as a graduated symbol in a diverging colour ramp.

Context: service: Snow monitoring WMS; group: Interpolated surfaces; keywords: snow depth; kriging; stations; colour ramp

Senses to respect:
- **stations**: weather or measuring stations, not railway stations
- **kriging**: geostatistical interpolation (krigeage / kriging / Kriging / kriging)
- **external drift**: kriging variant using a covariate, not 'drift' of a boat or a current
- **graduated symbol**: proportional/graduated symbology of a map
- **diverging colour ramp**: two-hue colour scheme around a midpoint

| | translation |
|---|---|
| fr | La profondeur de la neige est interpolée entre les stations par le kriging, en utilisant l’altitude comme dérive externe, et est affichée sous forme de symbole gradué dans une rampe de couleur divergente. |
| it | La profondità della neve viene interpolata tra le stazioni mediante il metodo Kriging, con l’altitudine come errore esterno, e visualizzata come simbolo graduato in una scala di colore divergente. |
| de | Die Schneehöhe wird zwischen den Stationen durch Kriging interpoliert, wobei die Höhenlage als externe Abweichung berücksichtigt wird, und als graduierter Symbol in einer verschiebenden Farbrampe angezeigt wird. |
| es | La profundidad de la nieve se interpola entre las estaciones mediante el método de kriging, con la altitud como desplazamiento externo, y se muestra como un símbolo graduado en una rampa de color divergente. |

Total: 583s, 5648 tokens in, 1842 out.
