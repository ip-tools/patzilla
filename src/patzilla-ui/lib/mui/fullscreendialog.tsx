// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// https://www.typescriptlang.org/docs/handbook/jsx.html
// https://material-ui.com/components/dialogs/#full-screen-dialogs
// https://reactjs.org/docs/state-and-lifecycle.html
// https://charleslbryant.gitbooks.io/hello-react-and-typescript/content/TypeScriptAndReact.html
// https://babeljs.io/blog/2015/07/07/react-on-es6-plus
import React from 'react';
import {SlideProps} from "@mui/material";
import Button from '@mui/material/Button';
import Dialog from '@mui/material/Dialog';
import ListItemText from '@mui/material/ListItemText';
import ListItemButton from '@mui/material/ListItemButton';
import List from '@mui/material/List';
import Divider from '@mui/material/Divider';
import AppBar from '@mui/material/AppBar';
import Toolbar from '@mui/material/Toolbar';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import SvgIcon from '@mui/material/SvgIcon';
import Slide from '@mui/material/Slide';
import type { TransitionProps } from '@mui/material/transitions';

// Define animation.
const Transition = React.forwardRef<unknown, TransitionProps>(function Transition(props, ref) {
  return <Slide direction="up" ref={ref} {...(props as SlideProps)} />;
});


// Component properties.
interface FullScreenDialogProps {
  open?: boolean;
}

// Component state.
interface FullScreenDialogState {
  open?: boolean;
}

// Component.
class FullScreenDialog extends React.Component<FullScreenDialogProps, FullScreenDialogState> {

  constructor(props) {
    super(props);
    this.state = {open: this.props.open};
  }

  /*
  open() {
    this.setState({isOpen: true});
  }
  */

  /*
  handleClickOpen() {
    this.setState({isOpen: true});
  }
  */

  handleClose = () => {
    this.setState({open: false});
  }

  render() {

    // Acquire "open" from state object, default value using object destructuring.
    // https://basarat.gitbooks.io/typescript/content/docs/destructuring.html
    const { open = false } = this.state;

    return (
      <div>
        <Dialog fullScreen open={open} onClose={this.handleClose} slots={{transition: Transition}}>
          <AppBar sx={{position: 'relative'}}>
            <Toolbar>
              <IconButton edge="start" color="inherit" onClick={this.handleClose} aria-label="Close">
                <SvgIcon>
                  <path d="M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z" />
                </SvgIcon>
              </IconButton>
              <Typography variant="h6" sx={{marginLeft: 2, flex: 1}}>
                ACME
              </Typography>
              <Button color="inherit" onClick={this.handleClose}>
                save
              </Button>
            </Toolbar>
          </AppBar>
          <List>
            <ListItemButton>
              <ListItemText primary="FooBar" secondary="Titania" />
            </ListItemButton>
            <Divider />
            <ListItemButton>
              <ListItemText primary="BazQux" secondary="Tethys" />
            </ListItemButton>
          </List>
        </Dialog>
      </div>
    );
  }
}

export default FullScreenDialog;
