
-- ---------------------------------------------------------------------------------------------
-- India's rules for Cruixo. This file is added to the end of Valhalla's own lua/graph.lua when the map is built.
-- Valhalla reads most road tags well, but it has no rules for India, takes a road without a surface for a smooth one, and lets a good
-- "surface" hide a bad "smoothness". What each tag does is written down in TAGS.md. Tests: python3 india_test.py
local plain_ways = ways_proc

local function open_to(v) return v == "yes" or v == "designated" or v == "permissive" or v == "official" end

-- How bad a surface is, in Valhalla's own steps: 0 smooth, 1 paved, 2 rough, 3 compacted, 4 dirt, 5 gravel, 6 path. nil: not a word Valhalla knows.
local grades = {
  {5, "unpaved"},
  {0, "paved", "pavement", "asphalt", "concrete", "cement", "chipseal", "metal"},
  {1, "tartan", "pavingstone", "paving_stones", "sett", "grass_paver", "rubber", "acrylic", "plastic"},
  {2, "cobblestone", "brick"},
  {3, "compacted", "wood", "boardwalk"},
  {4, "dirt", "natural", "earth", "ground", "mud", "clay", "laterite", "soil"},
  {5, "gravel", "pebblestone", "sand"},
  {6, "grass", "artificial_turf", "rock", "stepping_stones"},
}
local function grade(s)
  if s == nil then return nil end
  s = s:lower()
  if s == "stone" then return 2 end
  for _, g in ipairs(grades) do for i = 2, #g do if s:find(g[i], 1, true) then return g[1] end end end
  return nil
end
local bumpy = { intermediate = 2, bad = 3, very_bad = 4, horrible = 5, very_horrible = 6 }
local tracks = { grade1 = 2, grade2 = 3, grade3 = 4, grade4 = 5, grade5 = 6 }
local word = { [2] = "brick", [3] = "compacted", [4] = "ground", [5] = "gravel", [6] = "rock" }
-- Words mappers in India use that Valhalla does not know.
local local_words = { murram = "gravel", morrum = "gravel", muram = "gravel", moorum = "gravel", kutcha = "ground", kaccha = "ground", kacha = "ground", kachcha = "ground", wbm = "compacted", metalled = "asphalt", bitumen = "asphalt", tar = "asphalt", tarred = "asphalt", blacktop = "asphalt", bt = "asphalt", cc = "concrete" }
-- Roads that are often not what a map without a surface makes you think.
local small = { secondary = true, secondary_link = true, tertiary = true, tertiary_link = true, unclassified = true, residential = true, living_street = true, service = true, road = true }

local main = { trunk = true, trunk_link = true, primary = true, primary_link = true, secondary = true, secondary_link = true }
local shut = { military = true, army = true, defence = true, defense = true, restricted = true, forbidden = true, prohibited = true, closed = true, none = true }
local modes = { "motor_vehicle", "vehicle", "motorcar", "motorcycle", "moped", "mofa", "bicycle", "foot", "hgv", "bus", "psv", "taxi" }

-- Names. The banner and the voice should give a road's name in Latin letters where the map has one, and the local name otherwise.
-- Valhalla would hand over every language it finds, Urdu and Telugu among them.
local function other_script(s) -- letters that are neither Latin nor plain signs; looks at the first byte of each letter in UTF-8
  for i = 1, #s do local b = s:byte(i)
    if (b >= 0xCE and b <= 0xE0) or (b >= 0xE3 and b <= 0xED) or (b == 0xE1 and (s:byte(i + 1) or 0) < 0xB8) then return true end end
  return false
end
-- The pieces of a name that are in Latin letters: "Main Road (మెయిన్ రోడ్)" gives "Main Road". nil when there are none.
local function latin(s)
  if s == nil or s == "" then return nil end
  if not other_script(s) then return s:find("%a") and s or nil end
  local keep = {}
  for piece in s:gmatch("[^;/|()%[%]]+") do
    piece = piece:gsub("^[%s%-,]+", ""):gsub("[%s%-,]+$", "")
    if not other_script(piece) and piece:find("%a%a") then keep[#keep + 1] = piece end
  end
  return #keep > 0 and table.concat(keep, ";") or nil
end
local function readable(kv, base, more)
  local best = latin(kv[base]) or latin(kv[base .. ":en"]) or latin(kv[base .. ":lang:en"]) or (more and latin(kv[more]))
  if not best then return end
  for k in pairs(kv) do
    if type(k) == "string" and k:sub(1, #base + 1) == base .. ":" then
      local l = k:sub(#base + 2)
      if l ~= "ref" and l ~= "to" and (l:find("^%l%l%l?$") or l:find("^%l%l%l?%-%w+$") or l:find("^lang:")) then kv[k] = nil end
    end
  end
  kv[base] = best
end
local function names(kv)
  readable(kv, "name", "int_name")
  for _, k in ipairs({ "official_name", "tunnel:name", "destination", "destination:forward", "destination:backward", "destination:street" }) do readable(kv, k) end
  if latin(kv["name"]) and kv["official_name"] ~= nil and not latin(kv["official_name"]) then kv["official_name"] = nil end
end

function ways_proc(kv, nokeys)
  local h = kv["highway"]
  if nokeys == 0 or h == nil then return plain_ways(kv, nokeys) end

  -- Two-wheelers under other names.
  if kv["motorcycle"] == nil then
    kv["motorcycle"] = kv["two_wheeler"] or kv["two_wheelers"] or kv["motorbike"] or kv["motor_scooter"]
  end
  if kv["motorcycle:conditional"] == nil then kv["motorcycle:conditional"] = kv["two_wheeler:conditional"] end

  -- Expressways are closed to two-wheelers, bicycles and walkers, also where the map says that bikes may: pieces of the Hyderabad Outer Ring Road
  -- are marked motorcycle=yes by mistake. The few expressways that do let bikes on are lost by this, which only costs a bike some time.
  -- "motorroad" alone is not enough: mappers put it on NH44 and the Mumbai Delhi Highway too, where bikes are allowed and often have no other road.
  local name = ((kv["name"] or "") .. " " .. (kv["name:en"] or "") .. " " .. (kv["official_name"] or "")):lower()
  local limited = kv["motorroad"] == "yes" and (name:find("expressway", 1, true) or name:find("outer ring", 1, true) or name:find("freeway", 1, true))
  if h == "motorway" or h == "motorway_link" or (limited and not open_to(kv["motorcycle"])) then
    kv["motorcycle"] = "no"; kv["moped"] = "no"; kv["mofa"] = "no"; kv["bicycle"] = "no"; kv["foot"] = "no"
    kv["motorcycle:conditional"] = nil; kv["moped:conditional"] = nil; kv["bicycle:conditional"] = nil; kv["foot:conditional"] = nil
    if h == "motorway" and kv["oneway"] == nil then kv["oneway"] = "yes" end
  end

  -- A main road or flyover that shuts out motorcycles (J. J. Flyover, Sahar Elevated Road) is no place for a bicycle either, and a flyover none for walkers.
  -- The map mostly names only the motorcycle, and Valhalla would then send a bicycle up there.
  if kv["motorcycle"] ~= nil and (kv["motorcycle"]:lower() == "no" or shut[kv["motorcycle"]:lower()]) and main[h] then
    if kv["bicycle"] == nil and kv["cycleway"] == nil and kv["cycleway:left"] == nil and kv["cycleway:right"] == nil and kv["cycleway:both"] == nil then kv["bicycle"] = "no" end
    local high = (kv["bridge"] ~= nil and kv["bridge"] ~= "no") or name:find("flyover", 1, true) or name:find("elevated", 1, true) or name:find("expressway", 1, true) or name:find("sea link", 1, true)
    if high and kv["foot"] == nil and kv["sidewalk"] == nil and kv["sidewalk:left"] == nil and kv["sidewalk:right"] == nil and kv["sidewalk:both"] == nil then kv["foot"] = "no" end
  end

  -- A track that is called a trek or a hiking trail (Pullumedu to Sabarimala, through the tiger reserve) is for walkers, unless the map says that motors may use it.
  if h == "track" and (name:find("trek", 1, true) or name:find("treck", 1, true) or name:find("hiking", 1, true) or name:find("nature trail", 1, true) or name:find("walking trail", 1, true))
     and kv["motor_vehicle"] == nil and kv["vehicle"] == nil and kv["motorcar"] == nil and kv["motorcycle"] == nil and kv["access"] == nil then kv["motor_vehicle"] = "no" end

  -- The two service roads up to the Sabarimala temple are drawn as "permissive", but only goods tractors, at hours set by the High Court, and ambulances use them. Pilgrims walk.
  if kv["access"] == "permissive" and (name:find("swami ayyappan road", 1, true) or name:find("subramanian road", 1, true)) then kv["motor_vehicle"] = "no"; kv["bicycle"] = "no"; kv["foot"] = "yes" end

  if h == "steps" and kv["bicycle"] == nil and kv["ramp:bicycle"] == nil and kv["ramp"] == nil then kv["bicycle"] = "no" end

  -- Words for "closed" that Valhalla does not know, and would take for open.
  for _, k in ipairs({ "access", "motor_vehicle", "vehicle", "motorcar", "motorcycle", "bicycle", "foot" }) do
    if kv[k] ~= nil and shut[kv[k]:lower()] then kv[k] = "no" end
  end
  local st = kv["operational_status"] or kv["status"]
  if kv["abandoned"] == "yes" or kv["disused"] == "yes" or kv["razed"] == "yes" or kv["demolished"] == "yes" or kv["passable"] == "no"
     or (kv["construction"] == "yes" and h ~= "construction") or st == "closed" or st == "abandoned" then
    for _, k in ipairs(modes) do kv[k] = nil end
    kv["access"] = "no"
  end

  -- Valhalla knows hours for motor vehicles, not for "vehicle".
  if kv["motor_vehicle:conditional"] == nil then kv["motor_vehicle:conditional"] = kv["vehicle:conditional"] end

  -- Roads through dry river beds: shut in the rains.
  local season = (kv["seasonal"] or ""):lower()
  if (season == "dry_season" or season == "dry") and kv["access:conditional"] == nil then kv["access:conditional"] = "no @ (Jun 01-Oct 31)" end

  -- A lane too narrow for a car.
  local w = tonumber((kv["maxwidth:physical"] or kv["width"] or kv["est_width"] or ""):match("^%s*(%d+%.?%d*)%s*m?%s*$"))
  if w and w > 0 and w < 1.8 and kv["motorcar"] == nil then kv["motorcar"] = "no" end

  -- The worst of what is known about the ground counts.
  local s = kv["surface"]
  if s ~= nil and local_words[s:lower()] then s = local_words[s:lower()]; kv["surface"] = s end
  local g = grade(s)
  local b = math.max(bumpy[kv["smoothness"]] or -1, tracks[kv["tracktype"]] or -1)
  if kv["ford"] ~= nil and kv["ford"] ~= "no" then b = math.max(b, 4) end
  if b >= 2 and b > (g or -1) then kv["surface"] = word[b]
  elseif g == nil then
    -- Nothing known, or a word nobody understands. On smaller roads that counts as rough, which also lets the app say that it does not know.
    if small[h] and kv["smoothness"] ~= "excellent" and kv["smoothness"] ~= "good" then kv["surface"] = "brick" else kv["surface"] = nil end
  end
  names(kv)
  return plain_ways(kv, nokeys)
end

-- Barriers Valhalla does not know, and would drive through. People on foot and bicycles get past them, motors do not.
local plain_nodes = nodes_proc
local block = { barricade = true, log = true, stile = true, turnstile = true, ["full-height_turnstile"] = true, wicket_gate = true, step = true, door = true, rope = true, hampshire_gate = true, afc_gate = true }
function nodes_proc(kv, nokeys)
  if nokeys ~= 0 and kv["barrier"] ~= nil and block[kv["barrier"]] then kv["barrier"] = "block" end
  if nokeys ~= 0 and kv["name"] ~= nil then readable(kv, "name", "int_name") end
  return plain_nodes(kv, nokeys)
end
