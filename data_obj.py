import copy
import numpy as np
import pandas as pd
import streamlit as st
import DataObject as d
from pyproj import Transformer
import matplotlib.pyplot as plt

st.session_state.setdefault("master_data", None)
st.session_state.setdefault("data_objects", [])

OSGB36_to_WGS84_transformer = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy = True) # OSGB -> lat/long

def gray_text(disabled = False):
  return "color: rgb(150, 150, 150);" if disabled else ""

st.header("Managing Data Objects")

with st.expander(label = "Upload Datasets", expanded = True):
  # If both the applications and responses datasets have been uploaded, create the master DataObject from them.
  # If at least one is missing the master DataObject is set to None.
  def master_data_uploaders_on_change():
    if (st.session_state.applications_entry is not None and st.session_state.responses_entry is not None):
      st.session_state.applications_entry.seek(0)
      st.session_state.responses_entry.seek(0)
      
      match st.session_state.applications_entry.type:
        case "text/csv":
          applications_df = pd.read_csv(st.session_state.applications_entry)
        case "application/json":
          applications_df = pd.read_json(st.session_state.applications_entry)

      match st.session_state.responses_entry.type:
        case "text/csv":
          responses_df = pd.read_csv(st.session_state.responses_entry)
        case "application/json":
          responses_df = pd.read_json(st.session_state.responses_entry)

      st.session_state.master_data = d.DataObject("Master", applications_df, responses_df)
    else:
      st.session_state.master_data = None
  
  if "applications_entry" not in st.session_state or st.session_state.applications_entry is None:
    col1, col2 = st.columns([3, 9], gap = None)
    with col1:
      st.markdown(f"<div style='padding-top: 20px; padding-right: 15px; text-align: right'>Applications Dataset:</div>", unsafe_allow_html = True)
    with col2:
      st.session_state.applications_entry = st.file_uploader(label = "Upload the applications dataset", type = ["csv", "json"], max_upload_size = 2000, label_visibility = "collapsed") 
    
    if st.session_state.applications_entry is not None:
      master_data_uploaders_on_change()
      st.rerun()
  else:
    col1, col2 = st.columns([6, 6], gap = None)
    with col1:
      st.markdown(f"<div style='padding-top: 7.5px;'>Applications Dataset: {st.session_state.applications_entry.name}</div>", unsafe_allow_html = True)
    with col2:
      if st.button(label = "Upload New Applications Dataset"):
        st.session_state.applications_entry = None
        master_data_uploaders_on_change()
        st.rerun()

  if "responses_entry" not in st.session_state or st.session_state.responses_entry is None:
    col1, col2 = st.columns([3, 9], gap = None)
    with col1:
      st.markdown(f"<div style='padding-top: 20px; padding-right: 15px; text-align: right'>Responses Dataset:</div>", unsafe_allow_html = True)
    with col2:
      st.session_state.responses_entry = st.file_uploader(label = "Upload the responses dataset", type = ["csv", "json"], label_visibility = "collapsed", max_upload_size = 2000)
    if st.session_state.responses_entry is not None:
      master_data_uploaders_on_change()
      st.rerun()
  else:
    col1, col2 = st.columns([6, 6], gap = None)
    with col1:
      st.markdown(f"<div style='padding-top: 7.5px;'>Responses Dataset: {st.session_state.responses_entry.name}</div>", unsafe_allow_html = True)
    with col2:
      if st.button(label = "Upload New Responses Dataset"):
        st.session_state.responses_entry = None
        master_data_uploaders_on_change()
        st.rerun()
  "" # Adds a vertical space on the page
  if "applications_entry" in st.session_state and st.session_state.applications_entry is not None and "responses_entry" in st.session_state and st.session_state.responses_entry is not None:
    col1, col2 = st.columns([6, 6], gap = None)
    with col1:
      def assign():
        d.period_or_date_to_charities()
        st.toast(f"Assigned charities to the applications in the master data object based on period/date information")
      st.button("Assign Charities Based on Period/Date Information", disabled = "charities" in st.session_state.master_data.applications.keys(), on_click = assign)
    with col2:
      def assign():
        d.green_keywords()
        st.toast(f"Assigned climate change/green keywords to the application in the master data object based on the applications' descriptions")
      st.button("Assign Climate Change/Green Keywords", disabled = "green_keywords" in st.session_state.master_data.applications.keys(), on_click = assign)

def osbg_letters_to_nums(letters):
  """
  Takes a string of two letters and converts it to positional coordinates based on the British Ordinance Survey National Grid (OSNG)

  Args:
    letters (str):
      Two letters indicating a position in the OSNG (any two letter combintaion, excluding upper- or lowercase 'i').
      The letters should be capitalized, but the function uses `to_upper()`.
  
  Returns:
    set (integer):
      Two integers indicating where in the matrix the given letters are located and returns their position relative to the origin 'SV', where up and right are positive directions.
      The letters are given in the order (Easting, Northing), akin to x and y coordinates.
  """
  twenty_five_letters = [chr(i) for i in list(range(65, 73)) + list(range(74, 91))] # Removes the letter 'I'
  five_letters = [[char for char in twenty_five_letters[i:5 + i]] for i in range(0, 25, 5)] # Converts list of 25 letters to list of lists of 5 letter pair[[A,B,C,D,E],[F,G,H,J,K],...]
  letter_coords = [[first + second for first in five_letters[i // 5] for second in five_letters[i % 5]] for i in range(25)] # Creates full 5x5 matrix of 5x5 sub-matrices (25x25)
  for i in range(25): # Locates where in the matrix the given letters are located and returns their position relative to the origin 'SV', where up and right are positive directions
    try:
      return letter_coords[i].index(letters) - 10, 19 - i
    except:
      continue

def jcnas_to_osbg(coords):
  """
  Takes a coordinate in OSBG format and converts it to decimal latitude and longitude

  Args:
    coords (str):
      A string formatted "CC ##### #####", where 'C' is a character and '#' is a number.
      Neither character should be an 'I'.
  
  Returns:
    set (float):
      A set containing the decimal latitude and longitude in that order
  """
  prefixes = osbg_letters_to_nums(coords[:2])

  easting = int(f"{prefixes[0]}{coords[coords.index(" ") + 1:coords.rfind(" ")]}")
  northing = int(f"{prefixes[1]}{coords[coords.rfind(" ") + 1:]}")

  lon, lat = OSGB36_to_WGS84_transformer.transform(easting, northing)

  return lat, lon

with st.expander(label = "Create a Data Object"):
  col1, col2 = st.columns([1.25, 10.25], gap = None)
  with col1:
    st.markdown(f"<div style='padding-top: 7px; padding-right: 15px; text-align: right'; {gray_text(st.session_state.applications_entry is None or st.session_state.responses_entry is None)}>Name:</div>", unsafe_allow_html = True)
  with col2:
    creation_name_input = st.text_input(label = "Name", key = "DataObjectName", placeholder = "Enter data object name", disabled = st.session_state.applications_entry is None or st.session_state.responses_entry is None, label_visibility = "collapsed")
  
  # Creates a new DataObject with deep copies of the the master DataObject's datasets if the provided name isn't already being used.
  def creation_button_on_click():
    st.session_state.DataObjectName = ""
    st.session_state.data_objects.append(d.DataObject.from_dataobject(creation_name_input, st.session_state.master_data))
    st.toast(body = f"DataObject '{creation_name_input}' successfully created")
    
  obj_creation_button = st.button(label = "Create Object", disabled = st.session_state.applications_entry is None or st.session_state.responses_entry is None or creation_name_input in [""] + [obj.name for obj in st.session_state.data_objects], on_click = creation_button_on_click)
  if creation_name_input in [obj.name for obj in st.session_state.data_objects]:
    st.markdown(f"<div style='padding-bottom: 8px; color: rgb(255, 0, 0);'>Data object '{creation_name_input}' cannot be created because a data object with that name already exists</div>", unsafe_allow_html = True)

with st.expander(label = "Manage Data Objects"):
  def data_manager_formatting(data):
    return data if type(data) == str else st.session_state.data_objects[data].name
  col1, col2 = st.columns([3, 9], gap = None)
  with col1:
    st.markdown(f"<div style='padding-top: 7px; padding-right: 15px; text-align: right; {gray_text(len(st.session_state.data_objects) == 0)}'>Select a Data Object:</div>", unsafe_allow_html = True)
  with col2:
    data_manager_data_object_index = st.selectbox(label = "Select a data object",
                                                  options = ["No Selection"] + list(range(len(st.session_state.data_objects))),
                                                  key = "DataManagerDataObjectSelector",
                                                  format_func = data_manager_formatting,
                                                  disabled = len(st.session_state.data_objects) == 0,
                                                  label_visibility = "collapsed")
  data_manager_data_object = data_manager_data_object_index if type(data_manager_data_object_index) == str else st.session_state.data_objects[data_manager_data_object_index]
  
  col1, col2 = st.columns([3, 9], gap = None)
  with col1:
    st.markdown(f"<div style='padding-top: 7px; padding-right: 15px; text-align: right; {gray_text(len(st.session_state.data_objects) == 0 or data_manager_data_object == "No Selection",)}'>Manage Options:</div>", unsafe_allow_html = True)
  with col2:
    data_manager_options = st.selectbox(label = "Manage Options",
                                        options = ["No Selection", "Delete", "Reset", "Rename"],
                                        key = "DataManagerOptions",
                                        disabled = len(st.session_state.data_objects) == 0 or data_manager_data_object == "No Selection",
                                        label_visibility = "collapsed")
  
  if data_manager_data_object != "No Selection":
    match data_manager_options:
      case "Delete":
        data_delete_confirmation = st.toggle(label = f"Confirm deletion of {data_manager_data_object.name}", value = False)

        def delete_data():
          for i, obj in enumerate(st.session_state.data_objects):
            if obj.name == data_manager_data_object.name:
              st.session_state.data_objects.pop(i)
              break

          st.session_state.DataManagerDataObjectSelector = "No Selection"
          st.session_state.DataManagerOptions = "No Selection"
          st.toast(body = "DataObject Successfully Deleted")

        st.button(f"Delete {data_manager_data_object.name}", disabled = not data_delete_confirmation, on_click = delete_data)
      
      case "Reset":
        data_reset_confirmation = st.toggle(label = f"Confirm reset of {data_manager_data_object.name}", key = "data_reset_confirmation", value = False)

        def reset_data():
          for i, obj in enumerate(st.session_state.data_objects):
            if obj.name == data_manager_data_object.name:
              st.session_state.data_objects[i] = d.DataObject.from_dataobject(data_manager_data_object.name, st.session_state.master_data)
              break

          st.session_state.DataManagerDataObjectSelector = "No Selection"
          st.session_state.DataManagerOptions = "No Selection"
          st.toast(body = "DataObject Successfully Reset")

        st.button(f"Reset {data_manager_data_object.name}", disabled = not data_reset_confirmation, on_click = reset_data)
      
      case "Rename":
        data_new_name_text = st.text_input(label = "Enter New Name:", key = "DataNewNameText")
        if data_new_name_text in [obj.name for obj in st.session_state.data_objects]:
          st.markdown(":red[The new name cannot be the name of an existing DataObject]")
        elif data_new_name_text != "":
          def rename_data(old_name):
            for i in range(len(st.session_state.data_objects)):
              if old_name == data_manager_data_object.name:
                st.session_state.data_objects[i].name = st.session_state.DataNewNameText
                break
            st.toast(f"Renamed '{old_name}' to '{st.session_state.DataNewNameText}'")
            st.session_state.DataManagerDataObjectSelector = "No Selection"
            st.session_state.DataManagerOptions = "No Selection"
          st.button(label = "Rename", on_click = rename_data, args = (data_manager_data_object.name,))

  else:
    data_manager_options = "No Selection"

with st.expander(label = "View Datasets"):
  # Lets the user directly view (but not edit) the datasets of any DataObjects created, as well the master DataObject
  # Selecting 'No Selection' closes any open viewer
  # All master datasets must uploaded before this can be used, text will inform the user if they are missing one or more master datasets
  def data_viewer_formatting(data):
    return data if type(data) == str else data["name"]
  
  if st.session_state.master_data is not None:
    col1, col2 = st.columns([3, 9], gap = None)
    with col1:
      st.markdown(f"<div style='padding-top: 7px; padding-right: 15px; text-align: right; {gray_text(st.session_state.applications_entry is None and st.session_state.responses_entry is None)}'>Select a data object:</div>", unsafe_allow_html = True)
    with col2:
      data_viewer_selection = st.selectbox(label = "Select a dataset to view",
                                           options = ["No Selection"] + [data for obj in st.session_state.data_objects + [st.session_state.master_data] for data in [{"name" : f"{obj.name}: applications", "data" : obj.applications}, {"name" : f"{obj.name}: responses", "data" : obj.responses}]],
                                           format_func = data_viewer_formatting, key = "DataViewerSelecter",
                                           disabled = st.session_state.applications_entry is None and st.session_state.responses_entry is None,
                                           label_visibility = "collapsed")
    if data_viewer_selection != "No Selection":
      st.dataframe(data_viewer_selection["data"])
  else:
    st.text("Both an applications dataset and a responses dataset are required to be uploaded before any dataset can be viewed")
