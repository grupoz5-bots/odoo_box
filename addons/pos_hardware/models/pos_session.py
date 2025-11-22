# -*- coding: utf-8 -*-

from odoo import models, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class PosSession(models.Model):
    _inherit = 'pos.session'

    def _set_opening_control_data(self, cashbox_value, notes):
        """
        Bind session to hardware station when opening session.
        This is called when the session state changes to 'opened'.
        """
        _logger.info(f"PosSession: _set_opening_control_data called for session {self.id}")
        
        # Call parent method first to set state to 'opened'
        res = super(PosSession, self)._set_opening_control_data(cashbox_value, notes)
        
        for session in self:
            _logger.info(f"PosSession: Checking hardware binding for session {session.id} (Config: {session.config_id.name})")
            # Find station associated with this session's config
            station = self.env['pos.hardware.station'].search([
                ('pos_config_id', '=', session.config_id.id)
            ], limit=1)
            
            if station:
                _logger.info(f"PosSession: Found station {station.name} for config {session.config_id.name}")
                # If station is already bound to THIS session, do nothing
                if station.session_binding_id and station.session_binding_id.id == session.id:
                    _logger.info("PosSession: Station already bound to this session")
                    continue
                    
                # If station is bound to ANOTHER session, bind_session will raise UserError
                # which is good - prevents stealing hardware
                try:
                    station.bind_session(session.id)
                    _logger.info(f"PosSession: Successfully bound station {station.name} to session {session.id}")
                except Exception as e:
                    _logger.error(f"PosSession: Failed to bind station: {e}")
            else:
                _logger.warning(f"PosSession: No hardware station found for config {session.config_id.name}")
                
        return res

    def action_pos_session_closing_control(self):
        """
        Unbind session from hardware station when closing.
        """
        # We unbind BEFORE calling super, to ensure hardware is released 
        # even if super does complex things or if we want to ensure clean state
        for session in self:
            station = self.env['pos.hardware.station'].search([
                ('pos_config_id', '=', session.config_id.id)
            ], limit=1)
            
            if station and station.session_binding_id.id == session.id:
                station.unbind_session()
                
        return super(PosSession, self).action_pos_session_closing_control()
