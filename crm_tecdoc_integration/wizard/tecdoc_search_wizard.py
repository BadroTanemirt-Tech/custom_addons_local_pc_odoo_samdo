import requests
import json
import base64
from odoo import models, fields, api, _
from odoo.exceptions import UserError
from lxml import etree
import logging

_logger = logging.getLogger(__name__)

class TecDocSearchWizard(models.TransientModel):
    _name = 'tecdoc.search.wizard'
    _description = 'TecDoc Search Wizard (Pegasus 3.0 Standard)'

    crm_id = fields.Many2one('crm.lead', string="Opportunity")
    
    # --- 1. Vehicle Selection Fields ---
    search_brand = fields.Many2one('car.brand', string="Car Brand", help="Select Manufacturer")
    search_model = fields.Many2one('car.model', string="Car Model", 
                                   domain="[('brand_id', '=', search_brand)]", help="Select Model")
    
    search_engine = fields.Char(string="Engine / Type", 
                                help="Type engine details (e.g. 1.6, 2.0 TDI) to resolve exact Vehicle ID")
    
    tecdoc_vehicle_id = fields.Integer(string="TecDoc Vehicle ID (Hidden)")
    
    # --- 2. Search Criteria ---
    search_type = fields.Selection([
        ('part_number', 'By Part Number (OEM)'),
        ('vehicle', 'By Vehicle & Category/Name')
    ], string="Search Method", default='part_number')

    search_reference = fields.Char(string="Part Number / OEM")
    
    search_category = fields.Char(string="Category (Assembly Group)", 
                                  help="e.g. Filter, Brake, Engine")
    
    search_spare_name = fields.Char(string="Part Name / Keyword",
                                    help="Search by product name")
    
    # --- 3. Results ---
    result_ids = fields.Many2many(
        'tecdoc.product.cache', 
        string="Search Results",
        relation='tecdoc_wizard_cache_rel',
        column1='wizard_id',
        column2='cache_id'
    )
    has_searched = fields.Boolean(string="Has Searched", default=False)

    # --- UI Logic (Dynamic View) ---
    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        res = super().fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        if view_type == 'form' and res.get('arch'):
            arch = etree.fromstring(res['arch'])
            for field in arch.xpath("//field[@name='result_ids']"):
                for list_elem in field.xpath(".//list | .//tree"):
                    field.remove(list_elem)
                
                list_elem = etree.Element('list', create='0', delete='0', editable='bottom')
                etree.SubElement(list_elem, 'field', name='brand_car', string='Car Brand', optional="show")
                etree.SubElement(list_elem, 'field', name='model_name_ref', string='Car Model', optional="show")
                etree.SubElement(list_elem, 'field', name='compatibility', string='Compatibility', optional="hide")
                etree.SubElement(list_elem, 'field', name='product_category', string='Category', optional="show")
                etree.SubElement(list_elem, 'field', name='part_number', string='OEM / Ref')
                etree.SubElement(list_elem, 'field', name='brand_name', string='Product Brand')
                etree.SubElement(list_elem, 'field', name='product_name', string='Spare Name')
                img_field = etree.SubElement(list_elem, 'field', name='image_url', widget='url')
                img_field.text = 'View Image'
                field.append(list_elem)
            res['arch'] = etree.tostring(arch, encoding='unicode')
        return res

    @api.onchange('search_brand')
    def _onchange_search_brand(self):
        if self.search_brand:
            self.search_model = False
            self.search_engine = False
            self.tecdoc_vehicle_id = False
        
        if self.search_type == 'vehicle' and self.search_spare_name and not self.search_brand:
            return {'warning': {'title': _('Required'), 'message': _('Brand is required.')}}

    @api.onchange('search_model')
    def _onchange_search_model(self):
        self.search_engine = False
        self.tecdoc_vehicle_id = False

    # --- Helper to get Proxies ---
    # if your server is endpoint comment this fuction _get_proxies
    def _get_proxies(self):
        use_proxy = True
        if use_proxy:
            return {'http': 'socks5h://127.0.0.1:9090', 'https': 'socks5h://127.0.0.1:9090'}
        return {}

    # --- Main Search Logic ---
    def action_search(self):
        self.ensure_one()
        
        params = self.env['ir.config_parameter'].sudo()
        api_key = params.get_param('tecdoc.api_key')
        api_url = params.get_param('tecdoc.api_url')
        provider_id = int(params.get_param('tecdoc.provider_id') or 0)
        
        country_code = 'AE'
        lang_code = 'en'
        
        _logger.info(f"=== TecDoc Search Start ===")
        _logger.info(f"Provider: {provider_id}, Country: {country_code}, Type: {self.search_type}")

        payload = {}
        
        if self.search_type == 'part_number':
            if not self.search_reference:
                raise UserError(_("Please enter a Part Number / OEM Reference."))
            
            payload = {
                "getArticles": {
                    "articleCountry": country_code, 
                    "lang": lang_code,
                    "provider": provider_id,
                    "searchType": 10,
                    "searchQuery": self.search_reference,
                    "searchMatchType": "exact",
                    "includeImages": True,
                    "includeAll": True,
                    "perPage": 50
                }
            }
            _logger.info(f"Part Number Search: {self.search_reference}")

        elif self.search_type == 'vehicle':
            if not self.search_brand or not self.search_model:
                raise UserError(_("Car Brand and Car Model are required."))

            query_text = self.search_category or self.search_spare_name
            if not query_text:
                raise UserError(_("Please enter Part Name or Category to search."))

            # Strategy 1: Try with Brand + Model + Query
            _logger.info(f"Strategy 1: Searching with Brand={self.search_brand.name}, Model={self.search_model.name}, Query={query_text}")
            
            try:
                vehicle_ids = self._resolve_vehicle_ids(
                    api_url, api_key, provider_id, country_code, lang_code,
                    self.search_brand.name, self.search_model.name, self.search_engine
                )
            except Exception as e:
                _logger.warning(f"Vehicle resolution failed: {str(e)}")
                vehicle_ids = []
            
            if vehicle_ids:
                _logger.info(f"✓ Vehicle IDs Resolved: {vehicle_ids}")
                
                req_params = {
                    "articleCountry": country_code,
                    "lang": lang_code,
                    "provider": provider_id,
                    "linkageTargetType": "P",
                    "linkageTargetId": vehicle_ids[0],  # FIXED: Use single ID, not array
                    "includeImages": True,
                    "includeAll": True,
                    "perPage": 100,
                    "searchQuery": query_text.strip(),
                    "searchType": 99,
                    "searchMatchType": "prefix_or_suffix"
                }
                
                payload = {"getArticles": req_params}
                
                # Try this search first
                try:
                    full_url = api_url if not api_key else f"{api_url}?api_key={api_key}"
                    current_proxies = self._get_proxies()
                    response = requests.post(full_url, json=payload, timeout=30, proxies=current_proxies)
                    
                    if response.status_code == 200:
                        data = response.json()
                        articles_list = self._extract_articles(data)
                        
                        if articles_list:
                            _logger.info(f"✓ Strategy 1 Success: Found {len(articles_list)} articles")
                            self.result_ids = [(5, 0, 0)]
                            self._process_api_response(articles_list)
                            return {
                                'type': 'ir.actions.act_window',
                                'res_model': 'tecdoc.search.wizard',
                                'view_mode': 'form',
                                'res_id': self.id,
                                'target': 'new',
                            }
                        else:
                            _logger.warning("Strategy 1 returned 0 articles, trying Strategy 2...")
                except Exception as e:
                    _logger.warning(f"Strategy 1 failed: {str(e)}")
            
            # Strategy 2: Fallback to Brand + Query only (skip Model)
            _logger.info(f"Strategy 2: Searching with Brand={self.search_brand.name} only, Query={query_text}")
            
            # Get Manufacturer ID
            manu_id = self._get_manufacturer_id(api_url, api_key, provider_id, country_code, lang_code, self.search_brand.name)
            
            if manu_id:
                req_params = {
                    "articleCountry": country_code,
                    "lang": lang_code,
                    "provider": provider_id,
                    "mfrId": manu_id,
                    "includeImages": True,
                    "includeAll": True,
                    "perPage": 100,
                    "searchQuery": query_text.strip(),
                    "searchType": 99,
                    "searchMatchType": "prefix_or_suffix"
                }
                
                payload = {"getArticles": req_params}
            else:
                # Strategy 3: Universal search (Query only)
                _logger.info(f"Strategy 3: Universal search, Query={query_text}")
                
                req_params = {
                    "articleCountry": country_code,
                    "lang": lang_code,
                    "provider": provider_id,
                    "includeImages": True,
                    "includeAll": True,
                    "perPage": 100,
                    "searchQuery": query_text.strip(),
                    "searchType": 99,
                    "searchMatchType": "prefix_or_suffix"
                }
                
                payload = {"getArticles": req_params}

        try:
            full_url = api_url
            if api_key:
                full_url = f"{api_url}?api_key={api_key}"
            
            _logger.info(f"Request Payload: {json.dumps(payload, indent=2)}")
            
            current_proxies = self._get_proxies()
            response = requests.post(full_url, json=payload, timeout=30, proxies=current_proxies)
            
            _logger.info(f"Response Status: {response.status_code}")
            
            if response.status_code != 200:
                if response.status_code == 401:
                    raise UserError(_("Access Denied (401). Check your IP Whitelisting or SSH Tunnel."))
                raise UserError(f"TecDoc API Error: {response.status_code} - {response.text[:500]}")
            
            data = response.json()
            _logger.info(f"Response Keys: {list(data.keys())}")
            
            self.result_ids = [(5, 0, 0)]
            
            articles_list = self._extract_articles(data)
            
            if articles_list:
                _logger.info(f"✓ Found {len(articles_list)} articles")
                self._process_api_response(articles_list)
            else:
                total = data.get('totalMatchingArticles', 0)
                _logger.warning(f"No articles found. Total in DB: {total}")
                if total > 0:
                    raise UserError(_(
                        "TecDoc found %s matching items, but returned 0 results.\n\n"
                        "This usually means:\n"
                        "1. The search term is too generic\n"
                        "2. Try searching with OEM Part Number instead\n"
                        "3. Or browse by Assembly Groups (Category)"
                    ) % total)
                else:
                    raise UserError(_("No results found in TecDoc for this search."))

        except requests.exceptions.RequestException as e:
            _logger.exception("Connection Error")
            raise UserError(_("Connection Error: %s\n(Check your SSH Tunnel if using proxy)") % str(e))
        except UserError:
            raise
        except Exception as e:
            _logger.exception("Search Error")
            raise UserError(_("Error during search: %s") % str(e))

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'tecdoc.search.wizard',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def _extract_articles(self, data):
        """Extract articles list from various response formats"""
        if 'articles' in data and isinstance(data['articles'], list):
            return data['articles']
        
        if 'data' in data and 'array' in data['data']:
            return data['data']['array']
        
        if 'getArticles' in data:
            inner = data['getArticles']
            if 'articles' in inner:
                return inner['articles']
            if 'data' in inner and 'array' in inner['data']:
                return inner['data']['array']
        
        return []

    def _get_manufacturer_id(self, url, key, provider, country, lang, brand):
        """Helper function to get manufacturer ID only"""
        try:
            def get_req_url():
                return f"{url}?api_key={key}" if key else url
            
            current_proxies = self._get_proxies()
            search_brand_clean = brand.strip().lower()
            
            manu_payload = {
                "getLinkageTargets": {
                    "provider": int(provider),
                    "lang": lang,
                    "linkageTargetCountry": country,
                    "linkageTargetType": "P",
                    "includeMfrFacets": True,
                    "perPage": 0
                }
            }
            
            r = requests.post(get_req_url(), json=manu_payload, timeout=20, proxies=current_proxies)
            resp_data = r.json()
            
            mfr_facets = []
            if 'mfrFacets' in resp_data and 'counts' in resp_data['mfrFacets']:
                mfr_facets = resp_data['mfrFacets']['counts']
            elif 'data' in resp_data and 'mfrFacets' in resp_data['data']:
                if 'counts' in resp_data['data']['mfrFacets']:
                    mfr_facets = resp_data['data']['mfrFacets']['counts']
            
            for m in mfr_facets:
                if search_brand_clean in m.get('name', '').strip().lower():
                    return m['id']
            
            return None
        except:
            return None

    # --- IMPROVED: Returns ALL matching Vehicle IDs ---
    def _resolve_vehicle_ids(self, url, key, provider, country, lang, brand, model, engine_hint=None):
        """
        Returns a list of ALL Vehicle IDs that match the brand/model.
        This handles cases where model name is incomplete (e.g. 'X90' matches 'X90 PLUS').
        """
        try:
            def get_req_url():
                return f"{url}?api_key={key}" if key else url
            
            current_proxies = self._get_proxies()
            
            search_brand_clean = brand.strip().lower()
            search_model_clean = model.strip().lower()

            _logger.info(f"--- Vehicle Resolution START: {brand} {model} ({country}) ---")

            # STEP 1: Get Manufacturer ID
            manu_payload = {
                "getLinkageTargets": {
                    "provider": int(provider),
                    "lang": lang,
                    "linkageTargetCountry": country,
                    "linkageTargetType": "P",
                    "includeMfrFacets": True,
                    "perPage": 0
                }
            }
            
            _logger.info(f"Step 1 Payload: {json.dumps(manu_payload, indent=2)}")
            
            r = requests.post(get_req_url(), json=manu_payload, timeout=20, proxies=current_proxies)
            resp_data = r.json()
            
            # DEBUG: Log full response
            _logger.info(f"Manufacturer Response Keys: {list(resp_data.keys())}")
            
            # Check for error response
            if 'status' in resp_data and resp_data.get('status') != 200:
                _logger.error(f"TecDoc Error Response: {json.dumps(resp_data, indent=2)}")
                raise UserError(f"TecDoc API Error: {resp_data.get('statusText', 'Unknown error')}")
            
            # Try multiple extraction paths
            mfr_facets = []
            
            # Path 1: Direct mfrFacets
            if 'mfrFacets' in resp_data and 'counts' in resp_data['mfrFacets']:
                mfr_facets = resp_data['mfrFacets']['counts']
            
            # Path 2: Inside data.mfrFacets
            elif 'data' in resp_data and 'mfrFacets' in resp_data['data']:
                if 'counts' in resp_data['data']['mfrFacets']:
                    mfr_facets = resp_data['data']['mfrFacets']['counts']
            
            # Path 3: Inside getLinkageTargets wrapper
            elif 'getLinkageTargets' in resp_data:
                inner = resp_data['getLinkageTargets']
                if 'mfrFacets' in inner and 'counts' in inner['mfrFacets']:
                    mfr_facets = inner['mfrFacets']['counts']
                elif 'data' in inner and 'mfrFacets' in inner['data']:
                    if 'counts' in inner['data']['mfrFacets']:
                        mfr_facets = inner['data']['mfrFacets']['counts']
            
            _logger.info(f"Extracted {len(mfr_facets)} manufacturers")
            
            manu_id = None
            for m in mfr_facets:
                if search_brand_clean in m.get('name', '').strip().lower():
                    manu_id = m['id']
                    _logger.info(f"✓ Step 1: Found Manufacturer ID {manu_id} for '{brand}'")
                    break
            
            if not manu_id:
                available = [m.get('name') for m in mfr_facets[:20]]
                raise UserError(f"Brand '{brand}' not found in TecDoc. Available: {available}")

            # STEP 2: Get ALL Model Series that match (partial matching)
            model_payload = {
                "getLinkageTargets": {
                    "provider": int(provider),
                    "lang": lang,
                    "linkageTargetCountry": country,
                    "linkageTargetType": "P",
                    "mfrIds": {"array": [manu_id]},  # FIXED: Proper array format
                    "includeVehicleModelSeriesFacets": True,
                    "perPage": 0
                }
            }
            
            r = requests.post(get_req_url(), json=model_payload, timeout=20, proxies=current_proxies)
            resp_data = r.json()
            
            # DEBUG: Log response
            _logger.info(f"Model Series Response Keys: {list(resp_data.keys())}")
            
            # Try multiple extraction paths
            model_facets = []
            
            # Path 1: Direct vehicleModelSeriesFacets
            if 'vehicleModelSeriesFacets' in resp_data and 'counts' in resp_data['vehicleModelSeriesFacets']:
                model_facets = resp_data['vehicleModelSeriesFacets']['counts']
            
            # Path 2: Inside data
            elif 'data' in resp_data and 'vehicleModelSeriesFacets' in resp_data['data']:
                if 'counts' in resp_data['data']['vehicleModelSeriesFacets']:
                    model_facets = resp_data['data']['vehicleModelSeriesFacets']['counts']
            
            # Path 3: Inside getLinkageTargets wrapper
            elif 'getLinkageTargets' in resp_data:
                inner = resp_data['getLinkageTargets']
                if 'vehicleModelSeriesFacets' in inner and 'counts' in inner['vehicleModelSeriesFacets']:
                    model_facets = inner['vehicleModelSeriesFacets']['counts']
                elif 'data' in inner and 'vehicleModelSeriesFacets' in inner['data']:
                    if 'counts' in inner['data']['vehicleModelSeriesFacets']:
                        model_facets = inner['data']['vehicleModelSeriesFacets']['counts']
            
            _logger.info(f"Extracted {len(model_facets)} model series")
            
            potential_models = []
            for m in model_facets:
                model_name = m.get('name', '').lower()
                # IMPROVED: Partial matching (X90 matches X90 PLUS, X90 PRO, etc.)
                if search_model_clean in model_name or model_name.startswith(search_model_clean):
                    potential_models.append(m)
                    _logger.info(f"  → Found potential model: {m.get('name')} (ID: {m['id']})")
            
            if not potential_models:
                available = [m.get('name') for m in model_facets[:20]]
                raise UserError(f"Model '{model}' not found for {brand}. Available: {available}")

            # STEP 3: Get ALL Vehicle IDs from ALL matching Model Series
            all_vehicle_ids = []
            
            for candidate in potential_models:
                mod_id = candidate['id']
                
                vehicle_payload = {
                    "getLinkageTargets": {
                        "provider": int(provider),
                        "lang": lang,
                        "linkageTargetType": "P",
                        "mfrIds": {"array": [manu_id]},  # FIXED: Proper array format
                        "vehicleModelSeriesIds": {"array": [mod_id]},  # FIXED: Proper array format
                        "perPage": 100
                    }
                }
                
                vehicle_payload['getLinkageTargets']['linkageTargetCountry'] = country
                
                try:
                    r = requests.post(get_req_url(), json=vehicle_payload, timeout=15, proxies=current_proxies)
                    v_data = r.json()
                    
                    # Try multiple extraction paths
                    v_list = []
                    
                    # Path 1: Direct linkageTargets
                    if 'linkageTargets' in v_data:
                        v_list = v_data['linkageTargets']
                    
                    # Path 2: Inside data.array
                    elif 'data' in v_data and 'array' in v_data['data']:
                        v_list = v_data['data']['array']
                    
                    # Path 3: Inside getLinkageTargets wrapper
                    elif 'getLinkageTargets' in v_data:
                        inner = v_data['getLinkageTargets']
                        if 'linkageTargets' in inner:
                            v_list = inner['linkageTargets']
                        elif 'data' in inner and 'array' in inner['data']:
                            v_list = inner['data']['array']

                    if not v_list:
                        _logger.warning(f"  Model {mod_id} empty in {country}, trying global...")
                        if 'linkageTargetCountry' in vehicle_payload['getLinkageTargets']:
                            del vehicle_payload['getLinkageTargets']['linkageTargetCountry']
                        
                        r = requests.post(get_req_url(), json=vehicle_payload, timeout=15, proxies=current_proxies)
                        v_data = r.json()
                        
                        # Repeat extraction
                        if 'linkageTargets' in v_data:
                            v_list = v_data['linkageTargets']
                        elif 'data' in v_data and 'array' in v_data['data']:
                            v_list = v_data['data']['array']
                        elif 'getLinkageTargets' in v_data:
                            inner = v_data['getLinkageTargets']
                            if 'linkageTargets' in inner:
                                v_list = inner['linkageTargets']
                            elif 'data' in inner and 'array' in inner['data']:
                                v_list = inner['data']['array']

                    # Collect ALL valid vehicle IDs (remove incorrect filter)
                    for v in v_list:
                        vid = v.get('linkageTargetId')
                        if vid:  # Accept all IDs
                            all_vehicle_ids.append(vid)
                    
                    if v_list:
                        _logger.info(f"✓ Step 3: Found {len(v_list)} vehicles from Model '{candidate['name']}'")

                except Exception as e:
                    _logger.warning(f"  Error fetching vehicles for model {mod_id}: {str(e)}")
                    continue

            if not all_vehicle_ids:
                _logger.warning(f"Could not resolve vehicle IDs for {brand} {model} - will use fallback strategy")
                return []  # Return empty list instead of raising error

            # Return unique IDs
            return list(set(all_vehicle_ids))

        except UserError:
            raise
        except Exception as e:
            _logger.exception("Vehicle Resolution Error")
            return []  # Return empty list on error

    # --- IMPROVED: Fetch ALL linked vehicles for each article ---
    def _get_linked_vehicles(self, article_id):
        """Fetches ALL vehicles compatible with this article and returns formatted string"""
        params = self.env['ir.config_parameter'].sudo()
        api_key = params.get_param('tecdoc.api_key')
        api_url = params.get_param('tecdoc.api_url')
        provider_id = int(params.get_param('tecdoc.provider_id') or 0)
        
        if not article_id or article_id == '0':
            return "", ""

        full_url = f"{api_url}?api_key={api_key}" if api_key else api_url
        current_proxies = self._get_proxies()
        
        # Step 1: Get linked manufacturers
        mfr_payload = {
            "getArticleLinkedAllLinkingTargetManufacturer2": {
                "articleCountry": "AE",
                "country": "AE",
                "lang": "en",
                "provider": provider_id,
                "articleId": int(article_id),
                "linkingTargetType": "P"
            }
        }
        
        try:
            r = requests.post(full_url, json=mfr_payload, timeout=5, proxies=current_proxies)
            if r.status_code != 200:
                return "", ""
            
            mfr_data = r.json()
            manufacturers = []
            if 'data' in mfr_data and 'array' in mfr_data['data']:
                manufacturers = mfr_data['data']['array']
            
            if not manufacturers:
                return "", ""
            
            # Step 2: Get vehicles for each manufacturer (limit to avoid timeout)
            all_models = set()
            all_brands = set()
            
            for mfr in manufacturers[:5]:  # Limit to 5 manufacturers max
                mfr_id = mfr.get('manuId')
                mfr_name = mfr.get('manuName')
                
                if not mfr_id:
                    continue
                
                all_brands.add(mfr_name)
                
                # Get vehicles for this manufacturer
                vehicle_payload = {
                    "getArticleLinkedAllLinkingTarget4": {
                        "articleCountry": "AE",
                        "country": "AE",
                        "lang": "en",
                        "provider": provider_id,
                        "articleId": int(article_id),
                        "linkingTargetType": "P",
                        "linkingTargetManuId": mfr_id
                    }
                }
                
                try:
                    r2 = requests.post(full_url, json=vehicle_payload, timeout=5, proxies=current_proxies)
                    if r2.status_code == 200:
                        vehicle_data = r2.json()
                        if 'data' in vehicle_data and 'array' in vehicle_data['data']:
                            linkages = vehicle_data['data']['array']
                            
                            # Extract unique model series names
                            for link in linkages[:20]:  # Limit to avoid huge lists
                                if 'linkedVehicles' in link and 'array' in link['linkedVehicles']:
                                    for veh in link['linkedVehicles']['array']:
                                        model_name = veh.get('modelDesc')
                                        if model_name:
                                            all_models.add(model_name)
                except:
                    continue
            
            # Format output
            brands_str = ", ".join(sorted(all_brands)[:5])  # Max 5 brands
            models_str = ", ".join(sorted(all_models)[:8])  # Max 8 models
            
            return brands_str, models_str
            
        except Exception as e:
            _logger.warning(f"Failed to fetch linked vehicles for article {article_id}: {str(e)}")
            return "", ""

    def _process_api_response(self, items):
        """Process results and Extract ALL compatibility info - FIXED VERSION"""
        CacheModel = self.env['tecdoc.product.cache']
        new_ids = []

        search_brand_txt = self.search_brand.name if self.search_brand else ''
        search_model_txt = self.search_model.name if self.search_model else ''
        search_engine_txt = self.search_engine if self.search_engine else ''

        for item in items:
            # 1. Extract Correct ID
            tecdoc_id = str(item.get('articleId', ''))
            
            if (not tecdoc_id or tecdoc_id == '0') and item.get('genericArticles'):
                tecdoc_id = str(item['genericArticles'][0].get('legacyArticleId', ''))
            if not tecdoc_id or tecdoc_id == '0':
                tecdoc_id = str(item.get('legacyArticleId', ''))
            
            if not tecdoc_id or tecdoc_id == '0':
                continue

            # 2. Extract Data
            part_num = item.get('articleNumber', tecdoc_id)
            
            prod_name = item.get('genericArticleName')
            if not prod_name and item.get('genericArticles'):
                prod_name = item['genericArticles'][0].get('genericArticleDescription')
            if not prod_name:
                prod_name = 'Auto Part'

            brand_name = item.get('mfrName', item.get('brandName', 'Unknown Brand'))

            # 3. Category Extraction
            cat_name = ''
            
            if item.get('assemblyGroupName'):
                cat_name = item['assemblyGroupName']
            
            if not cat_name and item.get('genericArticles'):
                ga = item['genericArticles'][0]
                if ga.get('assemblyGroupName'):
                    cat_name = ga['assemblyGroupName']
                elif ga.get('genericArticleDescription'):
                    cat_name = ga['genericArticleDescription'].split()[0]
            
            if not cat_name:
                cat_name = prod_name.split()[0] if prod_name else 'Parts'

            # 4. Images
            img_url = False
            images = item.get('images', [])
            if not images and 'articleThumbnails' in item:
                images = item.get('articleThumbnails', [])

            if images:
                img_url = images[0].get('imageURL800') or images[0].get('imageURL400') or images[0].get('imageURL100')

            # ============================================================
            # 5. CRITICAL FIX: Check if this item already exists in cache
            # ============================================================
            existing = CacheModel.search([('tecdoc_article_id', '=', tecdoc_id)], limit=1)
            
            if existing:
                # EXISTING RECORD FOUND IN CACHE
                _logger.info(f"Found existing cache for article {tecdoc_id}")
                
                # If we have vehicle search criteria, UPDATE the cache with correct vehicle info
                if self.search_type == 'vehicle' and search_brand_txt and search_model_txt:
                    _logger.info(f"Updating cache with vehicle info: {search_brand_txt} {search_model_txt}")
                    
                    compat_str = f"Fits {search_brand_txt} {search_model_txt}"
                    if search_engine_txt:
                        compat_str += f" ({search_engine_txt})"
                    
                    # Update existing record with correct vehicle data
                    existing.write({
                        'part_number': part_num,
                        'product_name': prod_name,
                        'brand_name': brand_name,
                        'brand_car': search_brand_txt,
                        'model_name_ref': search_model_txt,
                        'product_category': cat_name,
                        'compatibility': compat_str,
                        'image_url': img_url,
                        'specs_json': json.dumps(item.get('articleCriteria', []))
                    })
                else:
                    # Part Number search - keep existing vehicle data if available
                    _logger.info(f"Part number search - preserving existing vehicle data")
                    
                    # Only update non-vehicle fields
                    update_vals = {
                        'part_number': part_num,
                        'product_name': prod_name,
                        'brand_name': brand_name,
                        'product_category': cat_name,
                        'image_url': img_url,
                        'specs_json': json.dumps(item.get('articleCriteria', []))
                    }
                    
                    # If cache has no vehicle data yet, fetch it from API
                    if (not existing.brand_car or existing.brand_car == "Multiple Brands" or 
                        not existing.model_name_ref or existing.model_name_ref == "Multiple Models"):
                        
                        _logger.info(f"Cache has no vehicle data, fetching from API...")
                        linked_brands, linked_models = self._get_linked_vehicles(tecdoc_id)
                        
                        if linked_brands and linked_models:
                            update_vals['brand_car'] = linked_brands
                            update_vals['model_name_ref'] = linked_models
                            update_vals['compatibility'] = f"Fits: {linked_brands} - {linked_models}"
                        else:
                            update_vals['brand_car'] = "Multiple Brands"
                            update_vals['model_name_ref'] = "Multiple Models"
                            update_vals['compatibility'] = "Universal / Fits Multiple Vehicles"
                    
                    existing.write(update_vals)
                
                new_ids.append(existing.id)
                
            else:
                # NEW RECORD - CREATE IN CACHE
                _logger.info(f"Creating new cache record for article {tecdoc_id}")
                
                # Determine vehicle compatibility
                compat_str = ""
                row_brand_car = ""
                row_model_car = ""
                
                if self.search_type == 'vehicle' and search_brand_txt and search_model_txt:
                    # Use search criteria
                    row_brand_car = search_brand_txt
                    row_model_car = search_model_txt
                    compat_str = f"Fits {search_brand_txt} {search_model_txt}"
                    if search_engine_txt:
                        compat_str += f" ({search_engine_txt})"
                else:
                    # Fetch real compatibility data from API
                    linked_brands, linked_models = self._get_linked_vehicles(tecdoc_id)
                    
                    if linked_brands and linked_models:
                        row_brand_car = linked_brands
                        row_model_car = linked_models
                        compat_str = f"Fits: {linked_brands} - {linked_models}"
                    else:
                        row_brand_car = "Multiple Brands"
                        row_model_car = "Multiple Models"
                        compat_str = "Universal / Fits Multiple Vehicles"

                vals = {
                    'tecdoc_article_id': tecdoc_id,
                    'part_number': part_num,
                    'product_name': prod_name,
                    'brand_name': brand_name,
                    'brand_car': row_brand_car,
                    'model_name_ref': row_model_car,
                    'product_category': cat_name,
                    'compatibility': compat_str,
                    'image_url': img_url,
                    'specs_json': json.dumps(item.get('articleCriteria', []))
                }
                
                if brand_name and brand_name != 'Unknown Brand':
                    self._sync_product_brand(brand_name)

                new_rec = CacheModel.create(vals)
                new_ids.append(new_rec.id)
        
        self.result_ids = [(6, 0, new_ids)]
        self.has_searched = True

    def _sync_product_brand(self, brand_name):
        try:
            if hasattr(self.env, 'product.brand'):
                brand_obj = self.env['product.brand']
                if not brand_obj.search([('name', '=', brand_name)], limit=1):
                    brand_obj.create({'name': brand_name})
        except:
            pass

    def action_add_to_opportunity(self):
        product_obj = self.env['product.product']
        msg_body = "<ul>"
        for cache_item in self.result_ids:
            if not cache_item.odoo_product_id:
                img_binary = self._get_image_from_url(cache_item.image_url)
                prod_vals = {
                    'name': f"{cache_item.brand_name} - {cache_item.part_number}",
                    'default_code': cache_item.part_number,
                    'type': 'consu',
                    'list_price': 0.0,
                    'image_1920': img_binary,
                    'description_sale': f"TecDoc Ref: {cache_item.tecdoc_article_id}\nCategory: {cache_item.product_category}\n{cache_item.compatibility}"
                }
                
                prod = product_obj.create(prod_vals)
                cache_item.odoo_product_id = prod.id
            else:
                prod = cache_item.odoo_product_id
            
            msg_body += f"<li>Added: <b>{prod.name}</b> (Ref: {cache_item.part_number})</li>"
        
        msg_body += "</ul>"
        if self.crm_id:
            self.crm_id.message_post(body=msg_body)
        return {'type': 'ir.actions.act_window_close'}

    def _get_image_from_url(self, url):
        if not url:
            return False
        try:
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                return base64.b64encode(resp.content)
        except:
            return False
        return False